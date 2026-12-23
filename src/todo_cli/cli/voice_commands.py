"""CLI commands for voice input."""

import click
from rich.console import Console
from rich.panel import Panel
from rich.text import Text


@click.group("voice")
def voice_group():
    """Voice input for task creation."""
    pass


@voice_group.command("add")
@click.option(
    "--duration", "-d", type=click.FloatRange(min=0, min_open=True), default=5.0, help="Recording duration in seconds"
)
@click.option("--provider", "-p", type=click.Choice(["local", "cloud"]), default="local", help="Transcription provider")
def voice_add(duration, provider):
    """Create a task using voice input.

    Records audio from your microphone and transcribes it into a task.
    Requires voice dependencies: pip install todo-cli[voice]
    """
    from ..application.task_commands import prepare_task_from_input
    from ..config import get_config
    from ..services.voice_input import AudioRecorder, CloudTranscriber, LocalTranscriber, VoiceToTask
    from .tasks import _save_new_task, format_todo_for_display, get_storage

    console = Console()
    config = get_config()

    # Check dependencies
    recorder = AudioRecorder()
    if not recorder.is_available():
        console.print("[red]Voice input requires audio dependencies.[/red]")
        console.print("Install with: [bold]pip install todo-cli\\[voice][/bold]")
        return

    # Set up transcriber
    transcriber: LocalTranscriber | CloudTranscriber
    if provider == "cloud":
        api_key = getattr(config, "voice_openai_api_key", None)
        if not api_key:
            console.print("[red]Cloud transcription requires an OpenAI API key.[/red]")
            console.print("Set voice_openai_api_key in your config.")
            return
        transcriber = CloudTranscriber(api_key=api_key)
    else:
        transcriber = LocalTranscriber(
            model_path=getattr(config, "voice_model_path", None), language=getattr(config, "voice_language", "en-us")
        )

    if not transcriber.is_available():
        console.print(f"[red]{provider} transcriber is not available.[/red]")
        console.print("Install voice dependencies: [bold]pip install todo-cli\\[voice][/bold]")
        return

    voice = VoiceToTask(transcriber=transcriber, recorder=recorder)

    # Record
    console.print(
        Panel(
            f"[bold green]Recording for {duration} seconds...[/bold green]\nSpeak your task now!",
            title="Voice Input",
            border_style="green",
        )
    )

    result = voice.record_and_transcribe(duration=duration)

    if not result or not result.text.strip():
        console.print("[yellow]No speech detected. Please try again.[/yellow]")
        return

    # Show transcription
    console.print("Transcription:", Text(result.text))
    console.print(f"[dim]Confidence: {result.confidence:.0%} | Duration: {result.duration_seconds:.1f}s[/dim]")

    # Show exactly what will be saved. Do not hold the write lock while prompting.
    todo = prepare_task_from_input(config=config, input_text=result.text).todo
    console.print("[bold]Parsed task:[/bold]", format_todo_for_display(todo, show_id=False))
    console.print("Project:", Text(todo.project))
    if click.confirm("Create this task?", default=True):
        _save_new_task(get_storage(), todo)
        console.print("[bold green]Added:[/bold green]", format_todo_for_display(todo))
    else:
        console.print("[yellow]Task creation cancelled.[/yellow]")


@voice_group.command("status")
def voice_status():
    """Check voice input availability and configuration."""
    from ..config import get_config
    from ..services.voice_input import AudioRecorder, CloudTranscriber, LocalTranscriber

    console = Console()
    config = get_config()

    console.print(Panel("[bold]Voice Input Status[/bold]", border_style="blue"))

    # Check audio recording
    recorder = AudioRecorder()
    if recorder.is_available():
        console.print("[green]Audio recording: Available[/green]")
    else:
        console.print("[red]Audio recording: Not available[/red]")
        console.print("  Install: [bold]pip install todo-cli\\[voice][/bold]")

    # Check local transcription
    local = LocalTranscriber()
    if local.is_available():
        console.print("[green]Local transcription (Vosk): Available[/green]")
    else:
        console.print("[yellow]Local transcription (Vosk): Not installed[/yellow]")
        console.print("  Install: [bold]pip install todo-cli\\[voice][/bold]")

    # Check cloud transcription
    api_key = getattr(config, "voice_openai_api_key", None)
    cloud = CloudTranscriber(api_key=api_key)
    if cloud.is_available():
        console.print("[green]Cloud transcription (OpenAI Whisper): Available[/green]")
    else:
        if api_key:
            console.print("[yellow]Cloud transcription: OpenAI package not installed[/yellow]")
        else:
            console.print("[yellow]Cloud transcription: No API key configured[/yellow]")
        console.print("  Install: [bold]pip install todo-cli\\[voice-cloud][/bold]")
        console.print("  Set voice_openai_api_key in config")


@voice_group.command("test")
@click.option(
    "--duration", "-d", type=click.FloatRange(min=0, min_open=True), default=3.0, help="Recording duration in seconds"
)
def voice_test(duration):
    """Test voice recording and transcription without creating a task."""
    from ..config import get_config
    from ..services.voice_input import AudioRecorder, VoiceToTask

    console = Console()
    config = get_config()

    recorder = AudioRecorder()
    if not recorder.is_available():
        console.print("[red]Audio recording not available. Install: pip install todo-cli\\[voice][/red]")
        return

    # Try to find any available transcriber
    voice = VoiceToTask(recorder=recorder)
    transcriber = voice.get_available_transcriber(config)

    if not transcriber:
        console.print("[red]No transcription backend available.[/red]")
        console.print("Install voice or voice-cloud dependencies.")
        return

    voice.transcriber = transcriber

    console.print(f"[bold]Recording for {duration} seconds...[/bold]")
    result = voice.record_and_transcribe(duration=duration)

    if result and result.text:
        console.print(f"\n[green]Transcription:[/green] {result.text}")
        console.print(f"[dim]Confidence: {result.confidence:.0%} | Duration: {result.duration_seconds:.1f}s[/dim]")
    else:
        console.print("[yellow]No speech detected.[/yellow]")
