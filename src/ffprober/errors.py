from pathlib import Path


class FFProbeError(Exception):
    """Erreur levée quand ffprobe ne peut pas analyser un fichier."""

    def __init__(self, filepath: Path | str, message: str, stderr: str | None = None):
        self.filepath = Path(filepath)
        self.stderr = stderr
        details = f"\n{stderr.strip()}" if stderr and stderr.strip() else ""
        super().__init__(f"{message} ({filepath}){details}")
