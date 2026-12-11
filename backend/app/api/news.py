import os
import uuid
from datetime import datetime
from math import ceil

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_admin
from app.database import get_db
from app.models.news import News
from app.models.user import User
from app.schemas.news import NewsCreate, NewsUpdate, NewsOut, NewsListResponse

router = APIRouter(prefix="/news", tags=["News"])

UPLOAD_DIR = "uploads/news"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _save_image(file: UploadFile) -> str:
    """Сохраняет загруженный файл и возвращает относительный путь."""
    ext = os.path.splitext(file.filename)[1] or ".jpg"
    filename = f"{uuid.uuid4().hex}{ext}"
    path = os.path.join(UPLOAD_DIR, filename)
    with open(path, "wb") as f:
        f.write(file.file.read())
    return path


def _delete_image(image_path: str | None):
    """Удаляет файл изображения, если он существует."""
    if image_path and os.path.exists(image_path):
        try:
            os.remove(image_path)
        except OSError:
            pass


def _parse_datetime(value: str | None) -> datetime | None:
    """Парсит строку даты/времени в datetime объект."""
    if not value:
        return None
    # Поддерживаем форматы: YYYY-MM-DDTHH:MM, YYYY-MM-DD HH:MM, YYYY-MM-DD
    for fmt in ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"]:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


@router.get("/", response_model=NewsListResponse)
def list_news(
    page: int = 1,
    per_page: int = 10,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Список новостей с пагинацией (доступно всем авторизованным)."""
    page = max(1, page)
    per_page = max(1, min(per_page, 100))
    
    total = db.query(func.count(News.id)).scalar() or 0
    pages = ceil(total / per_page) if total > 0 else 1
    
    items = (
        db.query(News)
        .order_by(News.published_at.desc().nullslast(), News.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    
    return NewsListResponse(
        items=[
            NewsOut(
                id=n.id,
                title=n.title,
                content=n.content,
                image_path=n.image_path,
                author_id=n.author_id,
                author_name=n.author.full_name if n.author else None,
                created_at=n.created_at,
                updated_at=n.updated_at,
                published_at=n.published_at,
            )
            for n in items
        ],
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )


@router.get("/{news_id}", response_model=NewsOut)
def get_news(
    news_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Одна новость по ID."""
    news = db.query(News).filter(News.id == news_id).first()
    if not news:
        raise HTTPException(status_code=404, detail="Новость не найдена")
    return NewsOut(
        id=news.id,
        title=news.title,
        content=news.content,
        image_path=news.image_path,
        author_id=news.author_id,
        author_name=news.author.full_name if news.author else None,
        created_at=news.created_at,
        updated_at=news.updated_at,
        published_at=news.published_at,
    )


@router.post("/", response_model=NewsOut, status_code=201)
def create_news(
    title: str = Form(..., min_length=1, max_length=255),
    content: str = Form(..., min_length=1),
    published_at: str | None = Form(None),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """Создать новость (только админ). Multipart form-data."""
    image_path = _save_image(image) if image else None
    pub_date = _parse_datetime(published_at)
    
    news = News(
        title=title,
        content=content,
        image_path=image_path,
        author_id=user.id,
        published_at=pub_date,
    )
    db.add(news)
    db.commit()
    db.refresh(news)
    
    return NewsOut(
        id=news.id,
        title=news.title,
        content=news.content,
        image_path=news.image_path,
        author_id=news.author_id,
        author_name=user.full_name,
        created_at=news.created_at,
        updated_at=news.updated_at,
        published_at=news.published_at,
    )


@router.put("/{news_id}", response_model=NewsOut)
def update_news(
    news_id: int,
    title: str | None = Form(None, min_length=1, max_length=255),
    content: str | None = Form(None, min_length=1),
    published_at: str | None = Form(None),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """Редактировать новость (только админ). Multipart form-data."""
    news = db.query(News).filter(News.id == news_id).first()
    if not news:
        raise HTTPException(status_code=404, detail="Новость не найдена")
    
    if title is not None:
        news.title = title
    if content is not None:
        news.content = content
    if published_at is not None:
        news.published_at = _parse_datetime(published_at)
    if image is not None:
        _delete_image(news.image_path)
        news.image_path = _save_image(image)
    
    news.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(news)
    
    return NewsOut(
        id=news.id,
        title=news.title,
        content=news.content,
        image_path=news.image_path,
        author_id=news.author_id,
        author_name=news.author.full_name if news.author else None,
        created_at=news.created_at,
        updated_at=news.updated_at,
        published_at=news.published_at,
    )


@router.delete("/{news_id}", status_code=204)
def delete_news(
    news_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """Удалить новость (только админ)."""
    news = db.query(News).filter(News.id == news_id).first()
    if not news:
        raise HTTPException(status_code=404, detail="Новость не найдена")
    
    _delete_image(news.image_path)
    db.delete(news)
    db.commit()
