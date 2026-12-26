from collections.abc import Callable
from pathlib import Path

MAX_FILE_BYTES = 100_000


class WorkspaceSandbox:
    def __init__(self, root_dir: str) -> None:
        self.root = Path(root_dir).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, relative_path: str) -> Path:
        clean = (relative_path or ".").strip()
        candidate = (self.root / clean).resolve()
        if not candidate.is_relative_to(self.root):
            raise ValueError(
                f"Acceso denegado: '{relative_path}' sale del sandbox {self.root}."
            )
        return candidate

    def list_files(self, path: str = ".") -> str:
        target = self._safe_path(path)
        if not target.exists():
            raise FileNotFoundError(f"No existe el directorio: {path}")
        if not target.is_dir():
            raise NotADirectoryError(f"La ruta no es un directorio: {path}")

        entries: list[str] = []
        for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if item.is_dir():
                entries.append(f"[DIR]  {item.name}/")
            else:
                size = item.stat().st_size
                entries.append(f"[FILE] {item.name} ({size} bytes)")
        return "\n".join(entries) if entries else "(directorio vacío)"

    def read_file(self, path: str) -> str:
        target = self._safe_path(path)
        if not target.is_file():
            raise FileNotFoundError(f"Archivo no encontrado: {path}")
        size = target.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ValueError(
                f"El archivo supera el límite de {MAX_FILE_BYTES} bytes ({size} bytes)."
            )
        return target.read_text(encoding="utf-8")

    def write_file(self, path: str, content: str) -> str:
        target = self._safe_path(path)
        if target == self.root:
            raise ValueError("Debes indicar un nombre de archivo, no la raíz.")
        encoded_size = len(content.encode("utf-8"))
        if encoded_size > MAX_FILE_BYTES:
            raise ValueError(
                f"El contenido supera el límite de {MAX_FILE_BYTES} bytes ({encoded_size} bytes)."
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        rel = target.relative_to(self.root)
        return f"Archivo guardado: {rel} ({encoded_size} bytes)"

    def edit_file(self, path: str, old_text: str, new_text: str) -> str:
        if not old_text:
            raise ValueError("old_text no puede estar vacío.")
        target = self._safe_path(path)
        if not target.is_file():
            raise FileNotFoundError(f"Archivo no encontrado: {path}")

        current = target.read_text(encoding="utf-8")
        occurrences = current.count(old_text)
        if occurrences == 0:
            raise ValueError("No se encontró el fragmento exacto old_text en el archivo.")
        if occurrences > 1:
            raise ValueError(
                f"El fragmento aparece {occurrences} veces; incluye más contexto para que sea único."
            )

        updated = current.replace(old_text, new_text, 1)
        encoded_size = len(updated.encode("utf-8"))
        if encoded_size > MAX_FILE_BYTES:
            raise ValueError(
                f"El resultado supera el límite de {MAX_FILE_BYTES} bytes ({encoded_size} bytes)."
            )
        target.write_text(updated, encoding="utf-8")
        rel = target.relative_to(self.root)
        return f"Archivo editado: {rel} ({encoded_size} bytes)"


def build_workspace_tools(root_dir: str) -> list[Callable[..., str]]:
    sandbox = WorkspaceSandbox(root_dir)

    def list_files(path: str = ".") -> str:
        """Lista archivos y subcarpetas dentro de una ruta relativa del workspace."""
        return sandbox.list_files(path)

    def read_file(path: str) -> str:
        """Lee y devuelve el contenido UTF-8 de un archivo dentro del workspace."""
        return sandbox.read_file(path)

    def write_file(path: str, content: str) -> str:
        """Crea o sobrescribe un archivo de texto dentro del workspace (crea subcarpetas si faltan)."""
        return sandbox.write_file(path, content)

    def edit_file(path: str, old_text: str, new_text: str) -> str:
        """Reemplaza un fragmento exacto y único (old_text) por new_text en un archivo existente del workspace."""
        return sandbox.edit_file(path, old_text, new_text)

    return [list_files, read_file, write_file, edit_file]
