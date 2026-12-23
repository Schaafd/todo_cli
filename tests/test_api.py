"""
Integration tests for web API
"""

import pytest
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient

from src.todo_cli.webapp.app import app
from src.todo_cli.webapp.database import DatabaseManager, reset_db
from src.todo_cli.webapp.storage_bridge import reset_storage_bridge
from src.todo_cli.config import ConfigModel


@pytest.fixture
def temp_dirs():
    """Create temporary directories"""
    with tempfile.TemporaryDirectory() as data_dir:
        with tempfile.TemporaryDirectory() as backup_dir:
            with tempfile.TemporaryDirectory() as db_dir:
                yield {
                    'data': Path(data_dir),
                    'backup': Path(backup_dir),
                    'db': Path(db_dir)
                }


@pytest.fixture
def test_db(temp_dirs):
    """Create test database"""
    import sys
    db_path = temp_dirs['db'] / "test.db"
    db = DatabaseManager(db_path)
    
    # Directly patch the module in sys.modules to ensure we're using the exact same module object
    import src.todo_cli.webapp.database
    src.todo_cli.webapp.database._db_manager = db
    
    # Also check sys.modules for any alternate import paths
    if 'todo_cli.webapp.database' in sys.modules:
        sys.modules['todo_cli.webapp.database']._db_manager = db
    
    yield db
    
    # Cleanup
    reset_db()


@pytest.fixture
def test_config(temp_dirs):
    """Create test configuration"""
    config = ConfigModel(
        data_dir=str(temp_dirs['data']),
        backup_dir=str(temp_dirs['backup']),
        default_project="inbox"
    )
    
    # Set global config
    import src.todo_cli.config as config_module
    config_module.Config._instance = config
    reset_storage_bridge()
    
    yield config
    
    # Cleanup
    config_module.Config._instance = None
    reset_storage_bridge()


@pytest.fixture
def client(test_db, test_config):
    """Create test client
    
    The test_db fixture sets up the database singleton, and test_config sets up
    the config singleton. We don't reset storage_bridge here because we want it
    to use the existing test_db singleton that was already configured.
    """
    return TestClient(app)


@pytest.fixture
def test_user(test_db):
    """Create test user"""
    return test_db.create_user(
        username="testuser",
        email="test@example.com",
        password="password123"
    )


@pytest.fixture
def auth_client(client, test_user):
    """Create authenticated test client"""
    # Login to get token
    response = client.post(
        "/login",
        data={
            "username": "testuser",
            "password": "password123",
        },
        follow_redirects=False
    )
    
    # Extract cookie
    cookies = response.cookies
    
    # Create new client with cookies
    authenticated_client = TestClient(app)
    authenticated_client.cookies = cookies
    
    return authenticated_client


class TestAuthentication:
    """Test authentication endpoints"""
    
    def test_login_success(self, client, test_user):
        """Test successful login"""
        response = client.post(
            "/login",
            data={
                "username": "testuser",
                "password": "password123",
            },
            follow_redirects=False
        )
        
        assert response.status_code == 302
        assert response.headers["location"] == "/dashboard"
        assert "access_token" in response.cookies
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=lax" in response.headers["set-cookie"]

    def test_logout_ends_only_this_browser_session(self, client, test_user, test_db):
        other = TestClient(app, base_url="https://testserver")
        login = {"username": test_user.username, "password": "password123", "remember": "true"}
        first = client.post("/login", data=login, follow_redirects=False)
        second = other.post("/login", data=login, follow_redirects=False)
        assert first.status_code == second.status_code == 302
        assert "Secure" in second.headers["set-cookie"]
        assert "Max-Age=2592000" in second.headers["set-cookie"]
        assert len(test_db.get_user_sessions(test_user.id)) == 2
        assert client.get("/logout", follow_redirects=False).status_code == 302
        assert "access_token" not in client.cookies
        assert len(test_db.get_user_sessions(test_user.id)) == 1
        assert other.get("/", follow_redirects=False).headers["location"] == "/dashboard"
        test_db.invalidate_user_sessions(test_user.id)
        assert other.get("/", follow_redirects=False).headers["location"] == "/login"

    def test_secure_registration_and_logout(self, client, test_db):
        https = TestClient(app, base_url="https://testserver")
        form = {"username": "traveler", "email": "traveler@example.com",
                "password": "sample-pass", "password_confirm": "sample-pass"}
        response = https.post("/register", data=form, follow_redirects=False)
        assert response.status_code == 302
        assert "Secure" in response.headers["set-cookie"]
        assert "HttpOnly" in response.headers["set-cookie"]
        assert https.get("/", follow_redirects=False).headers["location"] == "/dashboard"
        assert https.get("/logout", follow_redirects=False).status_code == 302
        assert https.get("/", follow_redirects=False).headers["location"] == "/login"
        assert https.get("/logout", follow_redirects=False).status_code == 302

    @pytest.mark.parametrize("password", ["short", "界" * 25])
    def test_registration_checks_bcrypt_limits_before_creating_user(self, client, test_db, password):
        form = {"username": "traveler", "email": "traveler@example.com",
                "password": password, "password_confirm": password}
        response = client.post("/register", data=form, follow_redirects=False)
        assert response.status_code == 400
        assert test_db.get_user_by_username("traveler") is None
    
    def test_login_failure(self, client, test_user):
        """Test failed login"""
        response = client.post(
            "/login",
            data={
                "username": "testuser",
                "password": "wrongpassword",
            }
        )
        
        assert response.status_code == 401
    
    def test_register_success(self, client):
        """Test successful registration"""
        response = client.post(
            "/register",
            data={
                "username": "newuser",
                "email": "new@example.com",
                "password": "password123",
                "password_confirm": "password123",
            },
            follow_redirects=False
        )
        
        assert response.status_code == 302
        assert response.headers["location"] == "/dashboard"
    
    def test_register_password_mismatch(self, client):
        """Test registration with mismatched passwords"""
        response = client.post(
            "/register",
            data={
                "username": "newuser",
                "email": "new@example.com",
                "password": "password123",
                "password_confirm": "different",
            }
        )
        
        assert response.status_code == 400
    
    def test_register_duplicate_username(self, client, test_user):
        """Test registration with duplicate username"""
        response = client.post(
            "/register",
            data={
                "username": "testuser",
                "email": "new@example.com",
                "password": "password123",
                "password_confirm": "password123",
            }
        )
        
        assert response.status_code == 400


class TestTaskAPI:
    """Test task API endpoints"""
    
    def test_get_tasks_empty(self, auth_client):
        """Test getting tasks when none exist"""
        response = auth_client.get("/api/tasks")
        
        assert response.status_code == 200
        data = response.json()
        assert "tasks" in data
        assert len(data["tasks"]) == 0
    
    def test_create_task(self, auth_client, test_user, test_config):
        """Test creating a task"""
        # First create a project
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge
        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        
        response = auth_client.post(
            "/api/tasks",
            json={
                "title": "Test task",
                "description": "Test description",
                "priority": "high",
                "project_id": "work",
                "tags": ["test"]
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "task_id" in data
        assert "task" in data
    
    def test_get_created_task(self, auth_client, test_user, test_config):
        """Test getting a created task"""
        # Create project and task
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge
        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        
        # Create via API
        create_response = auth_client.post(
            "/api/tasks",
            json={
                "title": "Test task",
                "project_id": "work",
            }
        )
        task_id = create_response.json()["task_id"]
        
        # Get via API
        response = auth_client.get(f"/api/tasks/{task_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert "task" in data
        assert data["task"]["id"] == task_id
        assert data["task"]["text"] == "Test task"
    
    def test_update_task(self, auth_client, test_user, test_config):
        """Test updating a task"""
        # Create project and task
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge
        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        task = bridge.create_task(test_user.id, "work", "Original text")
        
        # Update via API
        response = auth_client.put(
            f"/api/tasks/{task.id}",
            json={
                "title": "Updated text",
                "priority": "critical"
            }
        )
        
        assert response.status_code == 200
        assert response.json()["success"] is True
        
        # Verify update
        updated_task = bridge.get_task(test_user.id, task.id)
        assert updated_task.text == "Updated text"
    
    def test_schedule_round_trip_for_original_ios_client(self, auth_client, test_user):
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge

        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        result = auth_client.post("/api/tasks", json={
            "title": "Send proofs", "project_id": "work", "due_date": "2027-01-05",
            "due_time": "16:10", "reminder_minutes": 30,
        })
        assert result.status_code == 200, result.text
        created = result.json()["task"]
        task_id = created["id"]
        path = f"/api/tasks/{task_id}"
        assert created["due_time"] == "16:10" and created["reminder_minutes"] == 30
        assert auth_client.put(path, json={"due_date": "2027-01-06", "title": "Deliver proofs"}).status_code == 200
        refreshed = auth_client.get("/api/tasks").json()["tasks"][0]
        assert refreshed["due_date"].startswith("2027-01-06") and refreshed["reminder_minutes"] == 30
        assert auth_client.put(path, json={"reminder_minutes": 13}).status_code == 422
        assert auth_client.get(path).json()["task"]["due_time"] == "16:10"
        assert auth_client.put(path, json={"due_date": None}).status_code == 200
        current = bridge.get_task(test_user.id, task_id)
        assert current.text == "Deliver proofs" and current.due_date is None
        assert "zenDueTime" not in current.custom_fields and "zenAlertMinutes" not in current.custom_fields
        assert auth_client.put(path, json={"reminder_minutes": 30}).status_code == 422

    def test_calendar_views_show_shared_titles_and_alerts(self, auth_client, test_user):
        from datetime import date, timedelta
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge

        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "studio")
        for i, name in enumerate(("Review today", "Review tomorrow")):
            result = auth_client.post("/api/tasks", json={
                "title": name, "project_id": "studio", "due_time": "16:10", "reminder_minutes": 30,
                "due_date": (date.today() + timedelta(days=i)).isoformat(),
            })
            assert result.status_code == 200, result.text
        today = auth_client.get("/tasks/today")
        upcoming = auth_client.get("/tasks/upcoming")
        for page in (today, upcoming, auth_client.get("/tasks"), auth_client.get("/dashboard"),
                     auth_client.get("/projects/studio")):
            assert page.status_code == 200
            assert "16:10 · remind 30m" in page.text
        assert "Review today" in today.text and "Review tomorrow" not in today.text
        assert "Review tomorrow" in upcoming.text and "Review today" not in upcoming.text

    def test_toggle_task(self, auth_client, test_user, test_config):
        """Test toggling task completion"""
        # Create project and task
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge
        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        task = bridge.create_task(test_user.id, "work", "Test task")
        
        # Toggle via API
        response = auth_client.post(f"/api/tasks/{task.id}/toggle")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["completed"] is True
        
        # Toggle back
        response = auth_client.post(f"/api/tasks/{task.id}/toggle")
        data = response.json()
        assert data["completed"] is False
    
    def test_delete_task(self, auth_client, test_user, test_config):
        """Test deleting a task"""
        # Create project and task
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge
        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        task = bridge.create_task(test_user.id, "work", "Test task")
        
        # Delete via API
        response = auth_client.delete(f"/api/tasks/{task.id}")
        
        assert response.status_code == 200
        assert response.json()["success"] is True
        
        # Verify deletion
        deleted_task = bridge.get_task(test_user.id, task.id)
        assert deleted_task is None
    
    def test_filter_tasks_by_project(self, auth_client, test_user, test_config):
        """Test filtering tasks by project"""
        # Create projects and tasks
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge
        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        bridge.create_project_for_user(test_user.id, "personal")
        
        bridge.create_task(test_user.id, "work", "Work task")
        bridge.create_task(test_user.id, "personal", "Personal task")
        
        # Filter by work project
        response = auth_client.get("/api/tasks?project=work")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["tasks"]) == 1
        assert data["tasks"][0]["project"] == "work"


class TestProjectAPI:
    """Test project API endpoints"""
    
    def test_get_projects_empty(self, auth_client):
        """Test getting projects when none exist"""
        response = auth_client.get("/api/projects")
        
        assert response.status_code == 200
        data = response.json()
        assert "projects" in data
        assert len(data["projects"]) == 0
    
    def test_create_project(self, auth_client):
        """Test creating a project"""
        response = auth_client.post(
            "/api/projects",
            json={
                "name": "myproject",
                "description": "Test project",
                "color": "#FF0000"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["project_id"] == "myproject"
    
    def test_get_created_projects(self, auth_client, test_user, test_config):
        """Test getting created projects"""
        # Create projects
        from src.todo_cli.webapp.storage_bridge import get_storage_bridge
        bridge = get_storage_bridge()
        bridge.create_project_for_user(test_user.id, "work")
        bridge.create_project_for_user(test_user.id, "personal")
        
        # Get via API
        response = auth_client.get("/api/projects")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["projects"]) == 2
        project_names = [p["id"] for p in data["projects"]]
        assert "work" in project_names
        assert "personal" in project_names


class TestDashboard:
    """Test dashboard page"""
    
    def test_dashboard_requires_auth(self, client):
        """Test dashboard requires authentication"""
        response = client.get("/dashboard", follow_redirects=False)
        
        # Should redirect or return 401
        assert response.status_code in [302, 401]
    
    def test_dashboard_authenticated(self, auth_client):
        """Test dashboard with authentication"""
        response = auth_client.get("/dashboard")
        
        assert response.status_code == 200


def test_project_update_and_safe_removal(auth_client, test_user):
    from src.todo_cli.webapp.storage_bridge import get_storage_bridge

    bridge = get_storage_bridge()
    bridge.create_project_for_user(test_user.id, "inbox")
    bridge.create_project_for_user(test_user.id, "trips")
    task = bridge.create_task(test_user.id, "trips", "Book ticket")
    edited = auth_client.put("/api/projects/trips", json={"name": "Travel", "color": "#00FF00"})
    assert edited.status_code == 200, edited.text
    assert bridge.get_project(test_user.id, "trips").display_name == "Travel"
    assert auth_client.delete("/api/projects/trips").status_code == 200
    assert bridge.get_task(test_user.id, task.id).project == "inbox"
