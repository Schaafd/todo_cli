"""
FastAPI Web Application for Todo CLI
Terminal-inspired task management web interface
"""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, Request, Depends, HTTPException, status, Form
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn

from .auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    revoke_login,
)
from .database import get_db
from .storage_bridge import get_storage_bridge
from .models import (
    UserCreate,
    TaskCreate,
    TaskUpdate,
    ProjectCreate,
    ProjectUpdate,
)
from ..domain import TodoStatus, Priority
from ..application.task_schedule import SCHEDULE_FIELDS, schedule_response
from ..domain.schedule import schedule_label
from ..web.privacy import LocalBrowserPolicy

@asynccontextmanager
async def lifespan(_: FastAPI):
    """Application lifespan hooks."""
    # Database and storage bridge are initialized on first access
    yield


# Initialize FastAPI app
app = FastAPI(
    title="Todo CLI Web",
    description="Terminal-inspired task management",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(LocalBrowserPolicy)

# Resolve installed assets without relying on the caller's working directory.
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
templates.env.filters["task_schedule"] = schedule_label

# Add custom Jinja2 functions
def url_for(name: str, **path_params):
    """Generate URL for route name"""
    # For static files
    if name == 'static':
        path = path_params.get('path', '')
        return f"/static{path}"
    # For routes
    return app.url_path_for(name, **path_params)

templates.env.globals['url_for'] = url_for
templates.env.globals['get_flashed_messages'] = lambda **kwargs: []  # Flash messages not implemented yet


def render_template(
    request: Request,
    name: str,
    context: dict[str, Any] | None = None,
    status_code: int = status.HTTP_200_OK,
):
    """Render a Jinja template with Starlette's current request-first signature."""
    template_context = dict(context or {})
    template_context.setdefault("request", request)
    return templates.TemplateResponse(
        request=request,
        name=name,
        context=template_context,
        status_code=status_code,
    )


# ============================================================================
# Template Context Processors
# ============================================================================

def get_template_context(request: Request, current_user=None):
    """Get common template context"""
    context = {
        "request": request,
        "today": datetime.now().date(),
        "current_user": current_user,
    }
    
    if current_user:
        bridge = get_storage_bridge()
        projects = bridge.get_user_projects(current_user.id)
        tasks = bridge.get_user_tasks(current_user.id)
        context["projects"] = projects
        context["task_count"] = len(tasks)
    else:
        context["projects"] = []
        context["task_count"] = 0
    
    return context


# ============================================================================
# Authentication Routes
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Root redirect to login or dashboard"""
    # Check if user is authenticated
    try:
        user = await get_current_user(request)
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    except HTTPException:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page"""
    return render_template(request, "login.html")


@app.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    remember: Optional[bool] = Form(False),
):
    """Process login form"""
    user = authenticate_user(username, password)
    
    if not user:
        return render_template(
            request,
            "login.html",
            {
                "error": "Invalid username or password"
            },
            status_code=status.HTTP_401_UNAUTHORIZED
        )
    
    # Create access token
    access_token_expires = timedelta(days=30 if remember else 1)
    access_token = create_access_token(user, expires_delta=access_token_expires)
    
    # Set cookie and redirect
    response = RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        secure=request.url.scheme == "https",
        max_age=int(access_token_expires.total_seconds()) if remember else None,
        samesite="lax"
    )
    
    return response


@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Registration page"""
    return render_template(request, "register.html")


@app.post("/register")
async def register(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    password_confirm: str = Form(...),
):
    """Process registration form"""
    db = get_db()
    
    # Validation
    if len(password) < 8 or len(password.encode("utf-8")) > 72:
        return render_template(
            request, "register.html", {"error": "Choose at least 8 characters and at most 72 UTF-8 bytes."},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if password != password_confirm:
        return render_template(
            request,
            "register.html",
            {"error": "Passwords do not match"},
            status_code=status.HTTP_400_BAD_REQUEST
        )
    
    # Check if user exists
    if db.get_user_by_username(username):
        return render_template(
            request,
            "register.html",
            {"error": "Username already taken"},
            status_code=status.HTTP_400_BAD_REQUEST
        )
    
    if db.get_user_by_email(email):
        return render_template(
            request,
            "register.html",
            {"error": "Email already registered"},
            status_code=status.HTTP_400_BAD_REQUEST
        )
    
    # Create user
    try:
        user = db.create_user(username, email, password)
    except ValueError as e:
        return render_template(
            request,
            "register.html",
            {"error": str(e)},
            status_code=status.HTTP_400_BAD_REQUEST
        )
    
    # Auto-login after registration
    access_token = create_access_token(user)
    response = RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax"
    )
    
    return response


@app.get("/logout")
async def logout(request: Request):
    """Logout user"""
    revoke_login(request)
    response = RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    response.delete_cookie(key="access_token", httponly=True, secure=request.url.scheme == "https")
    return response


# ============================================================================
# Dashboard & Main Views
# ============================================================================

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, current_user=Depends(get_current_user)):
    """Dashboard page"""
    bridge = get_storage_bridge()
    context = get_template_context(request, current_user)
    
    # Get all user tasks
    all_tasks = bridge.get_user_tasks(current_user.id)
    
    # Calculate stats
    completed_tasks = [t for t in all_tasks if t.completed]
    today = datetime.now().date()
    today_tasks = [t for t in all_tasks if t.due_date and t.due_date.date() == today]
    overdue_tasks = [t for t in all_tasks if t.due_date and t.due_date.date() < today and not t.completed]
    
    context.update({
        "stats": {
            "total_tasks": len(all_tasks),
            "completed_tasks": len(completed_tasks),
            "due_today": len(today_tasks),
            "overdue": len(overdue_tasks),
        },
        "today_tasks": today_tasks[:5],
        "upcoming_tasks": [t for t in all_tasks if t.due_date and t.due_date.date() > today][:5],
        "recent_projects": bridge.get_user_projects(current_user.id)[:5],
    })
    
    return render_template(request, "dashboard.html", context)


@app.get("/tasks", response_class=HTMLResponse, name="tasks")
async def tasks_page(request: Request, current_user=Depends(get_current_user)):
    """Tasks list page"""
    bridge = get_storage_bridge()
    context = get_template_context(request, current_user)
    
    tasks = bridge.get_user_tasks(current_user.id)
    context.update({
        "tasks": tasks,
    })
    
    return render_template(request, "tasks.html", context)


@app.get("/tasks/today", response_class=HTMLResponse)
async def tasks_today(request: Request, current_user=Depends(get_current_user)):
    """Today's tasks page"""
    context = get_template_context(request, current_user)
    context.update({
        "tasks": [task for task in get_storage_bridge().get_user_tasks(current_user.id)
                  if task.is_open() and task.due_date and task.due_date.date() == context["today"]],
        "page_title": "Today's Tasks",
    })
    
    return render_template(request, "tasks.html", context)


@app.get("/tasks/upcoming", response_class=HTMLResponse)
async def tasks_upcoming(request: Request, current_user=Depends(get_current_user)):
    """Upcoming tasks page"""
    context = get_template_context(request, current_user)
    context.update({
        "tasks": [task for task in get_storage_bridge().get_user_tasks(current_user.id)
                  if task.is_open() and task.due_date and
                  context["today"] < task.due_date.date() <= context["today"] + timedelta(days=7)],
        "page_title": "Upcoming Tasks",
    })
    
    return render_template(request, "tasks.html", context)


@app.get("/projects", response_class=HTMLResponse, name="projects")
async def projects_page(request: Request, current_user=Depends(get_current_user)):
    """Projects list page"""
    bridge = get_storage_bridge()
    context = get_template_context(request, current_user)
    
    # Get all projects with task counts
    projects = bridge.get_user_projects(current_user.id)
    
    # Enrich projects with task statistics
    enriched_projects = []
    for project in projects:
        project_tasks = bridge.get_user_tasks(current_user.id, project_name=project.name)
        completed = sum(1 for t in project_tasks if t.completed)
        enriched_projects.append({
            "id": project.name,
            "name": project.display_name or project.name,
            "description": project.description,
            "color": project.color,
            "task_count": len(project_tasks),
            "completed_count": completed,
        })
    
    context.update({
        "projects": enriched_projects,
    })
    
    return render_template(request, "projects.html", context)


@app.get("/projects/{project_id}", response_class=HTMLResponse)
async def project_detail(
    request: Request,
    project_id: str,
    current_user=Depends(get_current_user)
):
    """Project detail page"""
    bridge = get_storage_bridge()
    context = get_template_context(request, current_user)
    
    # Get project
    projects = bridge.get_user_projects(current_user.id)
    project = next((p for p in projects if p.name == project_id), None)
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get all tasks for this project
    tasks = bridge.get_user_tasks(current_user.id, project_name=project.name)
    
    # Calculate statistics
    completed_tasks = [t for t in tasks if t.completed]
    active_tasks = [t for t in tasks if not t.completed]
    completion_rate = round((len(completed_tasks) / len(tasks) * 100) if tasks else 0)
    
    context.update({
        "project": {
            "id": project.name,
            "name": project.display_name or project.name,
            "description": project.description,
            "color": project.color,
        },
        "tasks": tasks,
        "stats": {
            "total_tasks": len(tasks),
            "completed_tasks": len(completed_tasks),
            "active_tasks": len(active_tasks),
            "completion_rate": completion_rate,
        }
    })
    
    return render_template(request, "project_detail.html", context)


@app.get("/analytics", response_class=HTMLResponse, name="analytics")
async def analytics_page(request: Request, current_user=Depends(get_current_user)):
    """Analytics page"""
    from collections import Counter
    bridge = get_storage_bridge()
    context = get_template_context(request, current_user)
    
    # Get all user tasks
    all_tasks = bridge.get_user_tasks(current_user.id)
    
    # Calculate basic stats
    completed_tasks = [t for t in all_tasks if t.completed]
    active_tasks = [t for t in all_tasks if not t.completed]
    today = datetime.now().date()
    due_today = [t for t in all_tasks if t.due_date and t.due_date.date() == today and not t.completed]
    overdue = [t for t in all_tasks if t.due_date and t.due_date.date() < today and not t.completed]
    
    # Calculate completion rate
    completion_rate = round((len(completed_tasks) / len(all_tasks) * 100) if all_tasks else 0)
    
    # This week's completions
    from datetime import timedelta
    week_start = today - timedelta(days=today.weekday())
    completed_this_week = sum(1 for t in completed_tasks 
                            if t.completed_date and t.completed_date.date() >= week_start)
    
    # Priority breakdown
    priority_counts = Counter(t.priority.value for t in all_tasks)
    priority_breakdown = dict(sorted(priority_counts.items(), 
                                    key=lambda x: ['critical', 'high', 'medium', 'low'].index(x[0]) 
                                    if x[0] in ['critical', 'high', 'medium', 'low'] else 999))
    
    # Project breakdown (top 5)
    project_counts = Counter(t.project for t in all_tasks)
    project_breakdown = dict(project_counts.most_common(5))
    
    # 7-day completion trend
    completion_trend = []
    max_completions = 0
    daily_counts = []
    
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        count = sum(1 for t in completed_tasks 
                   if t.completed_date and t.completed_date.date() == day)
        daily_counts.append(count)
        if count > max_completions:
            max_completions = count
    
    for i, count in enumerate(daily_counts):
        day = today - timedelta(days=6-i)
        percentage = (count / max_completions * 100) if max_completions > 0 else 0
        completion_trend.append({
            "label": day.strftime("%a"),
            "count": count,
            "percentage": percentage
        })
    
    # Top tags
    all_tags = []
    for task in all_tasks:
        all_tags.extend(task.tags)
    tag_counts = Counter(all_tags)
    top_tags = tag_counts.most_common(10)
    
    # Generate insights
    insights = []
    
    if completion_rate >= 80:
        insights.append({
            "icon": "🎯",
            "title": "High Completion Rate",
            "message": f"You're completing {completion_rate}% of your tasks! Keep up the excellent work."
        })
    
    if len(overdue) > 0:
        insights.append({
            "icon": "⚠️",
            "title": "Overdue Tasks",
            "message": f"You have {len(overdue)} overdue task{'s' if len(overdue) != 1 else ''}. Consider reviewing your priorities."
        })
    
    if completed_this_week >= 10:
        insights.append({
            "icon": "🔥",
            "title": "Productive Week",
            "message": f"You've completed {completed_this_week} tasks this week. You're on fire!"
        })
    
    if len(active_tasks) > 20:
        insights.append({
            "icon": "📋",
            "title": "Many Active Tasks",
            "message": f"You have {len(active_tasks)} active tasks. Consider breaking them into smaller chunks."
        })
    
    context.update({
        "stats": {
            "total_tasks": len(all_tasks),
            "active_tasks": len(active_tasks),
            "completed_tasks": len(completed_tasks),
            "completion_rate": completion_rate,
            "due_today": len(due_today),
            "overdue": len(overdue),
            "completed_this_week": completed_this_week,
        },
        "priority_breakdown": priority_breakdown,
        "project_breakdown": project_breakdown,
        "completion_trend": completion_trend,
        "top_tags": top_tags,
        "insights": insights,
    })
    
    return render_template(request, "analytics.html", context)


@app.post("/tasks/create", name="create_task")
async def create_task_form(
    request: Request,
    current_user=Depends(get_current_user),
    title: str = Form(...),
    project: str = Form("inbox"),
    priority: str = Form("medium"),
):
    """Create task from form submission"""
    bridge = get_storage_bridge()
    
    try:
        bridge.create_task(
            current_user.id,
            project,
            title,
            priority=Priority(priority) if priority else Priority.MEDIUM,
        )
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    except Exception as e:
        # For now, just redirect back - in production would show error message
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)


# ============================================================================
# API Routes
# ============================================================================

@app.get("/api/tasks")
async def api_get_tasks(
    current_user=Depends(get_current_user),
    project: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
):
    """Get all tasks for current user with optional filtering"""
    bridge = get_storage_bridge()
    
    # Parse filters
    status_filter = TodoStatus(status) if status else None
    priority_filter = Priority(priority) if priority else None
    
    tasks = bridge.get_user_tasks(
        current_user.id,
        project_name=project,
        status=status_filter,
        priority=priority_filter
    )
    
    return {
        "tasks": [
            {
                "id": t.id,
                "text": t.text,
                "project": t.project,
                "status": t.status.value,
                "completed": t.completed,
                "priority": t.priority.value,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                **schedule_response(t),
                "tags": t.tags,
                "created_at": t.created.isoformat() if hasattr(t, 'created') and t.created else None,
            }
            for t in tasks
        ]
    }


@app.get("/api/tasks/{task_id}")
async def api_get_task(task_id: int, current_user=Depends(get_current_user)):
    """Get single task"""
    bridge = get_storage_bridge()
    task = bridge.get_task(current_user.id, task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return {
        "task": {
            "id": task.id,
            "text": task.text,
            "project": task.project,
            "status": task.status.value,
            "completed": task.completed,
            "priority": task.priority.value,
            "due_date": task.due_date.isoformat() if task.due_date else None,
            **schedule_response(task),
            "tags": task.tags,
            "description": task.description if hasattr(task, 'description') else None,
            "created_at": task.created.isoformat() if hasattr(task, 'created') and task.created else None,
        }
    }


@app.post("/api/tasks")
async def api_create_task(
    task: TaskCreate,
    current_user=Depends(get_current_user)
):
    """Create new task"""
    bridge = get_storage_bridge()
    
    # Check if user has access to project
    project_name = task.project_id or "inbox"
    
    try:
        # Create task
        new_task = bridge.create_task(
            current_user.id,
            project_name,
            task.title,
            description=task.description,
            priority=Priority(task.priority) if task.priority else Priority.MEDIUM,
            tags=task.tags or [],
            **task.model_dump(include=set(SCHEDULE_FIELDS), exclude_unset=True),
        )
        
        return {
            "success": True,
            "task_id": new_task.id,
            "task": {
                "id": new_task.id,
                "text": new_task.text,
                "project": new_task.project,
                "priority": new_task.priority.value,
                "due_date": new_task.due_date.isoformat() if new_task.due_date else None,
                **schedule_response(new_task),
            }
        }
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create task: {str(e)}")


@app.put("/api/tasks/{task_id}")
async def api_update_task(
    task_id: int,
    task: TaskUpdate,
    current_user=Depends(get_current_user)
):
    """Update task"""
    bridge = get_storage_bridge()
    
    # Build updates dict
    updates: dict[str, Any] = {}
    if task.title is not None:
        updates["text"] = task.title
    if task.description is not None:
        updates["description"] = task.description
    if task.priority is not None:
        updates["priority"] = Priority(task.priority)
    updates.update(task.model_dump(include=set(SCHEDULE_FIELDS), exclude_unset=True))
    if task.tags is not None:
        updates["tags"] = task.tags
    if task.completed is not None:
        updates["completed"] = task.completed
        updates["status"] = TodoStatus.COMPLETED if task.completed else TodoStatus.PENDING
    
    try:
        updated_task = bridge.update_task(current_user.id, task_id, **updates)
        
        if not updated_task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return {"success": True}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@app.post("/api/tasks/{task_id}/toggle")
async def api_toggle_task(task_id: int, current_user=Depends(get_current_user)):
    """Toggle task completion status"""
    bridge = get_storage_bridge()
    
    try:
        updated_task = bridge.toggle_task_completion(current_user.id, task_id)
        
        if not updated_task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return {
            "success": True,
            "completed": updated_task.completed
        }
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


@app.delete("/api/tasks/{task_id}")
async def api_delete_task(task_id: int, current_user=Depends(get_current_user)):
    """Delete task"""
    bridge = get_storage_bridge()
    
    try:
        success = bridge.delete_task(current_user.id, task_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Task not found")
        
        return {"success": True}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))


# ============================================================================
# Project API Routes
# ============================================================================

@app.get("/api/projects")
async def api_get_projects(current_user=Depends(get_current_user)):
    """Get all projects for current user"""
    bridge = get_storage_bridge()
    projects = bridge.get_user_projects(current_user.id)
    
    return {
        "projects": [
            {
                "id": p.name,
                "name": p.display_name or p.name,
                "description": p.description,
                "color": p.color,
                "task_count": p.task_count if hasattr(p, 'task_count') else 0,
                "completed_count": p.completed_count if hasattr(p, 'completed_count') else 0,
            }
            for p in projects
        ]
    }


@app.get("/api/projects/{project_id}")
async def api_get_project(project_id: str, current_user=Depends(get_current_user)):
    """Get single project"""
    bridge = get_storage_bridge()
    projects = bridge.get_user_projects(current_user.id)
    project = next((p for p in projects if p.name == project_id), None)
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get task counts
    project_tasks = bridge.get_user_tasks(current_user.id, project_name=project.name)
    completed = sum(1 for t in project_tasks if t.completed)
    
    return {
        "project": {
            "id": project.name,
            "name": project.display_name or project.name,
            "description": project.description,
            "color": project.color,
            "task_count": len(project_tasks),
            "completed_count": completed,
        }
    }


@app.post("/api/projects")
async def api_create_project(
    project: ProjectCreate,
    current_user=Depends(get_current_user)
):
    """Create new project"""
    bridge = get_storage_bridge()
    
    try:
        new_project = bridge.create_project_for_user(
            current_user.id,
            project.name,
            description=project.description,
            color=project.color
        )
        
        return {
            "success": True,
            "project_id": new_project.name,
            "project": {
                "id": new_project.name,
                "name": new_project.display_name or new_project.name,
                "description": new_project.description,
                "color": new_project.color,
            }
        }
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create project: {str(e)}")


@app.put("/api/projects/{project_id}")
async def api_update_project(
    project_id: str,
    project: ProjectUpdate,
    current_user=Depends(get_current_user)
):
    """Update project"""
    bridge = get_storage_bridge()
    
    # Check if project exists and user has access
    projects = bridge.get_user_projects(current_user.id)
    existing_project = next((p for p in projects if p.name == project_id), None)
    
    if not existing_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    try:
        saved = bridge.update_project(
            current_user.id, project_id, description=project.description,
            color=project.color, display_name=project.name,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail="Project access required") from exc
    if not saved:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"success": True}


@app.delete("/api/projects/{project_id}")
async def api_delete_project(
    project_id: str,
    current_user=Depends(get_current_user)
):
    """Delete project (moves tasks to inbox)"""
    bridge = get_storage_bridge()
    
    # Check if project exists and user has access
    projects = bridge.get_user_projects(current_user.id)
    existing_project = next((p for p in projects if p.name == project_id), None)
    
    if not existing_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Don't allow deleting inbox
    if project_id.lower() == "inbox":
        raise HTTPException(status_code=400, detail="Cannot delete inbox project")
    
    try:
        removed = bridge.delete_project(current_user.id, project_id, move_to="inbox")
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail="Delete access and write access to inbox are required") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not removed:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"success": True}


# ============================================================================
# Error Handlers
# ============================================================================

@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException):
    """404 error handler"""
    return render_template(
        request,
        "error.html",
        {
            "error_code": 404,
            "error_message": "Page not found"
        },
        status_code=404
    )


@app.exception_handler(500)
async def server_error_handler(request: Request, exc: Exception):
    """500 error handler"""
    return render_template(
        request,
        "error.html",
        {
            "error_code": 500,
            "error_message": "Internal server error"
        },
        status_code=500
    )


# ============================================================================
# Main Entry Point
# ============================================================================

def main():
    """Run the web application"""
    uvicorn.run(
        "todo_cli.webapp.app:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_level="info"
    )


if __name__ == "__main__":
    main()
