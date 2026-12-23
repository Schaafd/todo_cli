"""Service exports loaded on demand so local commands stay lightweight."""

from importlib import import_module

_MODULES = {
    "QueryEngine": "query_engine",
    "TaskRecommendationEngine": "recommendations",
    "get_context_suggestions": "recommendations",
    "get_energy_suggestions": "recommendations",
    "ExportManager": "export",
    "ExportFormat": "export",
    "NotificationManager": "notifications",
    "NotificationType": "notifications",
    "NotificationPreferences": "notifications",
    "ProductivityAnalyzer": "analytics",
    "AnalyticsTimeframe": "analytics",
    "AnalyticsReport": "analytics",
    "ProductivityScore": "analytics",
    "ProjectAnalyzer": "project_analytics",
    "ProjectHealthScore": "project_analytics",
    "ProjectForecast": "project_analytics",
    "TimeTracker": "time_tracking",
    "TimeReport": "time_tracking",
    "ProductivityHeatmap": "time_tracking",
    "WorkPattern": "time_tracking",
    "EstimationAccuracy": "time_tracking",
    "DashboardManager": "dashboard",
    "Dashboard": "dashboard",
    "Widget": "dashboard",
    "WidgetType": "dashboard",
    "PluginManager": "plugins",
    "PluginType": "plugins",
    "PluginStatus": "plugins",
    "VoiceToTask": "voice_input",
    "VoiceTranscriber": "voice_input",
    "LocalTranscriber": "voice_input",
    "CloudTranscriber": "voice_input",
    "AudioRecorder": "voice_input",
    "TranscriptionResult": "voice_input",
    "CollaborationDB": "collaboration",
    "CollaborationManager": "collaboration",
    "ProjectRole": "collaboration",
    "ActivityType": "collaboration",
    "SharedProject": "collaboration",
    "ProjectMember": "collaboration",
    "ActivityEntry": "collaboration",
    "TaskComment": "collaboration",
    "RealtimeManager": "realtime",
    "WebSocketClient": "realtime",
    "realtime_manager": "realtime",
}
__all__ = list(_MODULES)


def __getattr__(name: str):
    if name not in _MODULES:
        raise AttributeError(name)
    value = getattr(import_module(f".{_MODULES[name]}", __name__), name)
    globals()[name] = value
    return value
