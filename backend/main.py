"""
FastAPI 主应用 - Qwen3-TTS 声音克隆服务
"""
import os
import time
import uuid
import asyncio
from datetime import datetime, date, timedelta
from typing import Optional
import torch
import librosa
import soundfile as sf
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel
import redis
from qwen_tts import Qwen3TTSModel

from config import settings
from models import Base, User, InvitationCode, Task, UsageLog
from auth import hash_password, verify_password, create_access_token, decode_access_token

# ==================== 应用初始化 ====================

app = FastAPI(
    title="Qwen3-TTS 声音克隆服务",
    description="基于 Qwen3-TTS-12Hz-1.7B-Base 的声音克隆 API",
    version="1.0.0"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 数据库连接
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, pool_recycle=3600)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Redis 连接
redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

# 全局模型实例
tts_model = None

# 全局请求锁（防止内存不足，一次只处理一个请求）
processing_lock = asyncio.Lock()

# 确保目录存在
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.OUTPUT_DIR, exist_ok=True)



# ==================== 数据库依赖 ====================

def get_db():
    """获取数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==================== Pydantic 模型 ====================

class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    invitation_code: str


class LoginRequest(BaseModel):
    username: str
    password: str


class CloneResponse(BaseModel):
    task_id: str
    audio_url: str
    processing_time: int
    remaining_quota: int


class UserInfoResponse(BaseModel):
    user_id: int
    username: str
    email: str
    daily_quota: int
    remaining_quota: int


# ==================== 工具函数 ====================

def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """
    JWT 认证中间件 - 获取当前用户
    """
    auth_header = request.headers.get("Authorization")
    
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供认证令牌"
        )
    
    token = auth_header.replace("Bearer ", "")
    payload = decode_access_token(token)
    
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌无效或已过期"
        )
    
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌数据错误"
        )
    
    # 检查 JWT 黑名单（可选，用于注销功能）
    if redis_client.exists(f"jwt_blacklist:{token}"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="令牌已被注销"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或已被禁用"
        )
    
    return user


def get_remaining_quota(user_id: int) -> int:
    """获取用户今日剩余配额"""
    today = date.today().isoformat()
    key = f"quota:{user_id}:{today}"
    
    used = redis_client.get(key)
    if used is None:
        return settings.DAILY_QUOTA
    
    return max(0, settings.DAILY_QUOTA - int(used))


def decrease_quota(user_id: int, db: Session) -> None:
    """扣减用户配额"""
    today = date.today().isoformat()
    key = f"quota:{user_id}:{today}"
    
    # 增加使用计数
    redis_client.incr(key)
    # 设置过期时间为明天零点
    redis_client.expireat(key, int((datetime.now().replace(hour=0, minute=0, second=0) + timedelta(days=1)).timestamp()))


def log_usage(user_id: int, action: str, request: Request, db: Session) -> None:
    """记录使用日志"""
    log = UsageLog(
        user_id=user_id,
        action=action,
        ip_address=request.client.host,
        user_agent=request.headers.get("User-Agent", "")
    )
    db.add(log)
    db.commit()


def validate_audio_file(file_path: str) -> None:
    """验证音频文件"""
    try:
        # 加载音频
        audio, sr = librosa.load(file_path, sr=None)
        duration = librosa.get_duration(y=audio, sr=sr)
        
        # 检查时长
        if duration < settings.MIN_AUDIO_DURATION:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"音频时长不足 {settings.MIN_AUDIO_DURATION} 秒"
            )
        
        if duration > settings.MAX_AUDIO_DURATION:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"音频时长超过 {settings.MAX_AUDIO_DURATION} 秒"
            )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"音频文件无效: {str(e)}"
        )


# ==================== 模型加载 ====================

@app.on_event("startup")
async def load_model():
    """启动时加载模型（常驻内存）"""
    global tts_model
    
    print("=" * 60)
    print(f"正在加载模型: {settings.MODEL_NAME}")
    print("请耐心等待，首次加载可能需要下载模型文件（约 7GB）...")
    print("=" * 60)
    
    start_time = time.time()
    
    try:
        # 在线程池中执行同步的模型加载（避免阻塞事件循环）
        import asyncio
        loop = asyncio.get_event_loop()
        
        def _load_model():
            return Qwen3TTSModel.from_pretrained(
                settings.MODEL_NAME,
                device_map="cpu",
                dtype=torch.float32,  # CPU 必须使用 float32
                low_cpu_mem_usage=True,
            )
        
        # 在默认线程池中执行同步加载
        tts_model = await loop.run_in_executor(None, _load_model)
        
        load_time = int(time.time() - start_time)
        print("=" * 60)
        print(f"✅ 模型加载成功！耗时: {load_time}秒")
        print(f"✅ 内存占用约: 7GB")
        print(f"✅ 服务已就绪，可以开始使用")
        print("=" * 60)
        
    except Exception as e:
        print("=" * 60)
        print(f"❌ 模型加载失败: {e}")
        print("=" * 60)
        import traceback
        traceback.print_exc()
        raise



# ==================== API 路由 ====================

@app.get("/")
async def root():
    """健康检查"""
    model_status = "ready" if tts_model is not None else "loading"
    return {
        "service": "Qwen3-TTS 声音克隆服务",
        "status": "running",
        "model": settings.MODEL_NAME,
        "model_status": model_status,
        "version": "1.0.0"
    }


@app.get("/api/health")
async def health_check():
    """详细健康检查"""
    if tts_model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="模型正在加载中，请稍候..."
        )
    
    return {
        "status": "healthy",
        "model_loaded": True,
        "model_name": settings.MODEL_NAME
    }



@app.post("/api/register")
async def register(req: RegisterRequest, db: Session = Depends(get_db)):
    """
    用户注册
    """
    # 验证密码长度（bcrypt 限制 72 字节）
    if len(req.password.encode('utf-8')) > 72:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="密码过长，请使用 72 字节以内的密码"
        )
    
    # 验证邀请码
    invite = db.query(InvitationCode).filter(InvitationCode.code == req.invitation_code).first()
    
    if not invite:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邀请码无效"
        )
    
    if invite.used_count >= invite.max_uses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邀请码已达使用上限"
        )
    
    if invite.expires_at and invite.expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邀请码已过期"
        )
    
    # 检查用户名和邮箱是否已存在
    if db.query(User).filter(User.username == req.username).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名已存在"
        )
    
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="邮箱已被注册"
        )
    
    # 创建用户
    user = User(
        username=req.username,
        email=req.email,
        password_hash=hash_password(req.password),
        invitation_code=req.invitation_code,
        daily_quota=settings.DAILY_QUOTA
    )
    db.add(user)
    
    # 更新邀请码使用次数
    invite.used_count += 1
    
    db.commit()
    
    return {"message": "注册成功", "username": req.username}


@app.post("/api/login")
async def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """
    用户登录
    """
    user = db.query(User).filter(User.username == req.username).first()
    
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账号已被禁用"
        )
    
    # 生成 JWT Token
    token = create_access_token({"user_id": user.id})
    
    # 记录登录日志
    log_usage(user.id, "login", request, db)
    
    return {
        "token": token,
        "user_id": user.id,
        "username": user.username,
        "email": user.email
    }


@app.get("/api/user/info", response_model=UserInfoResponse)
async def get_user_info(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取当前用户信息
    """
    remaining = get_remaining_quota(user.id)
    
    return UserInfoResponse(
        user_id=user.id,
        username=user.username,
        email=user.email,
        daily_quota=user.daily_quota,
        remaining_quota=remaining
    )


@app.post("/api/tts/clone", response_model=CloneResponse)
async def clone_voice(
    request: Request,
    ref_audio: UploadFile = File(..., description="参考音频文件 (3-10秒, wav/mp3/flac/m4a)"),
    ref_text: str = Form("", description="参考音频的文字内容（可选，提供更准确）"),
    target_text: str = Form(..., description="要合成的文字内容"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    声音克隆 API
    
    - 上传 3-10 秒参考音频
    - 可选提供参考音频的转录文本（提供更准确，不提供也能用）
    - 输入要合成的目标文本
    - 返回生成的音频 URL
    """
    # 检查模型是否加载完成
    if tts_model is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="模型正在加载中，请稍候再试..."
        )
    
    # 获取锁，防止并发导致内存溢出
    if processing_lock.locked():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="服务器正在处理其他请求，请稍后重试（约需30-60秒）"
        )
    
    async with processing_lock:
        return await _clone_voice_internal(request, ref_audio, ref_text, target_text, user, db)



async def _clone_voice_internal(
    request: Request,
    ref_audio: UploadFile,
    ref_text: str,
    target_text: str,
    user: User,
    db: Session
) -> CloneResponse:
    """内部克隆逻辑（带锁保护）"""
    # 1. 检查配额
    remaining = get_remaining_quota(user.id)
    if remaining <= 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"今日配额已用完，请明天再试（每日限制 {user.daily_quota} 次）"
        )
    
    # 2. 验证文本长度
    if len(target_text) > settings.MAX_TEXT_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"目标文本过长，最多 {settings.MAX_TEXT_LENGTH} 字"
        )
    
    if not target_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="目标文本不能为空"
        )
    
    # 3. 验证音频文件
    if ref_audio.size > settings.MAX_AUDIO_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"音频文件过大，最大 {settings.MAX_AUDIO_SIZE_MB}MB"
        )
    
    # 检查文件扩展名
    allowed_extensions = [".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg"]
    file_ext = os.path.splitext(ref_audio.filename)[1].lower()
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的音频格式，仅支持: {', '.join(allowed_extensions)}"
        )
    
    # 4. 生成任务 ID
    task_id = str(uuid.uuid4())
    
    # 5. 保存上传的音频
    upload_filename = f"{task_id}_ref{file_ext}"
    upload_path = os.path.join(settings.UPLOAD_DIR, upload_filename)
    
    with open(upload_path, "wb") as f:
        content = await ref_audio.read()
        f.write(content)
    
    # 6. 验证音频文件有效性
    try:
        validate_audio_file(upload_path)
    except HTTPException:
        os.remove(upload_path)  # 删除无效文件
        raise
    
    # 7. 创建任务记录
    task = Task(
        user_id=user.id,
        task_id=task_id,
        reference_audio_path=upload_path,
        reference_text=ref_text,
        target_text=target_text,
        status="processing"
    )
    db.add(task)
    db.commit()
    
    # 8. 模型推理（同步阻塞）
    start_time = time.time()
    
    try:
        print(f"🎤 开始声音克隆任务: {task_id}")
        print(f"   - 用户: {user.username}")
        print(f"   - 参考音频: {upload_path}")
        print(f"   - 参考文本: {ref_text if ref_text else '(未提供)'}")
        print(f"   - 目标文本: {target_text[:50]}{'...' if len(target_text) > 50 else ''}")
        
        # 创建 voice clone prompt
        # 如果用户提供了 ref_text，使用文本+音频模式（更准确）
        # 如果没有提供，使用纯音频模式
        use_text_mode = bool(ref_text and ref_text.strip())
        print(f"   - 克隆模式: {'文本+音频' if use_text_mode else '纯音频'}")
        
        prompt = tts_model.create_voice_clone_prompt(
            ref_audio=upload_path,
            ref_text=ref_text if use_text_mode else None,
            x_vector_only_mode=not use_text_mode
        )
        print(f"   ✓ 声音特征提取完成")
        
        # 生成音频
        with torch.no_grad():
            wavs, sr = tts_model.generate_voice_clone(
                text=target_text,
                language="Chinese",  # 自动检测，或根据需要调整
                voice_clone_prompt=prompt
            )
        print(f"   ✓ 音频合成完成")
        
        # 保存生成的音频
        output_filename = f"{task_id}.wav"
        output_path = os.path.join(settings.OUTPUT_DIR, output_filename)
        sf.write(output_path, wavs[0], sr)
        print(f"   ✓ 音频已保存: {output_path}")
        
        # 计算处理时间
        processing_time = int(time.time() - start_time)
        print(f"   ✓ 处理完成，耗时: {processing_time}秒")
        
        # 更新任务状态
        task.status = "completed"
        task.result_audio_path = output_path
        task.processing_time = processing_time
        task.completed_at = datetime.utcnow()
        db.commit()
        
        # 删除临时上传文件
        os.remove(upload_path)
        
        # 扣减配额
        decrease_quota(user.id, db)
        
        # 记录使用日志
        log_usage(user.id, "clone", request, db)
        
        # 获取剩余配额
        remaining_quota = get_remaining_quota(user.id)
        
        return CloneResponse(
            task_id=task_id,
            audio_url=f"/files/{output_filename}",
            processing_time=processing_time,
            remaining_quota=remaining_quota
        )
        
    except Exception as e:
        # 记录失败
        import traceback
        error_detail = traceback.format_exc()
        
        # 打印详细错误到日志
        print(f"❌ 音频生成失败:")
        print(f"   用户: {user.username}")
        print(f"   任务ID: {task_id}")
        print(f"   错误: {str(e)}")
        print(f"   详细堆栈:\n{error_detail}")
        
        task.status = "failed"
        task.error_message = str(e)
        db.commit()
        
        # 清理文件
        if os.path.exists(upload_path):
            os.remove(upload_path)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"音频生成失败: {str(e)}"
        )


@app.get("/api/tasks")
async def get_tasks(
    limit: int = 10,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取用户的任务历史
    """
    tasks = db.query(Task).filter(Task.user_id == user.id).order_by(Task.created_at.desc()).limit(limit).all()
    
    return {
        "tasks": [
            {
                "task_id": task.task_id,
                "target_text": task.target_text,
                "status": task.status,
                "audio_url": f"/files/{os.path.basename(task.result_audio_path)}" if task.result_audio_path else None,
                "processing_time": task.processing_time,
                "created_at": task.created_at.isoformat(),
            }
            for task in tasks
        ]
    }


@app.post("/api/logout")
async def logout(request: Request, user: User = Depends(get_current_user)):
    """
    用户登出（将 Token 加入黑名单）
    """
    auth_header = request.headers.get("Authorization")
    token = auth_header.replace("Bearer ", "")
    
    # 将 Token 加入黑名单，过期时间为 JWT 的剩余有效期
    redis_client.setex(
        f"jwt_blacklist:{token}",
        settings.JWT_EXPIRE_DAYS * 24 * 60 * 60,
        "1"
    )
    
    return {"message": "登出成功"}


# ==================== 错误处理 ====================

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """统一错误响应格式"""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
