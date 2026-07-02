from __future__ import annotations

import json
import os
import queue
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from PIL import Image, ImageOps

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    DND_AVAILABLE = True
    BaseTk = TkinterDnD.Tk
except Exception:
    DND_FILES = ""
    DND_AVAILABLE = False
    BaseTk = tk.Tk


SUPPORTED_INPUT_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
OUTPUT_FORMAT_MAP = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP"}
OUTPUT_EXTENSION_MAP = {"png": ".png", "jpg": ".jpg", "webp": ".webp"}
RESIZE_MODE_ORIGINAL = "original"
RESIZE_MODE_WIDTH = "width"
RESIZE_MODE_HEIGHT = "height"
RESIZE_MODE_WIDTH_HEIGHT = "width_height"
INVALID_FILENAME_CHARS = set('<>:"/\\|?*')
MAX_RECENT_FILES = 20
DEFAULT_WINDOW_WIDTH = 1320
DEFAULT_WINDOW_HEIGHT = 900
DEFAULT_MAX_WORKERS = min(8, max(2, os.cpu_count() or 4))

try:
    RESAMPLE_LANCZOS = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLE_LANCZOS = Image.LANCZOS


TRANSLATIONS = {
    "ja": {
        "app_title": "画像一括変換ツール",
        "app_subtitle": "まとめて変換、リサイズ、圧縮。元画像はそのまま残します。",
        "menu_file": "ファイル",
        "menu_edit": "編集",
        "menu_view": "表示",
        "menu_language": "言語",
        "menu_help": "ヘルプ",
        "menu_add_files": "画像を追加",
        "menu_output_dir": "出力フォルダを選択",
        "menu_open_recent": "最近使ったファイル",
        "menu_open_config": "config.json を開く",
        "menu_exit": "終了",
        "menu_remove_selected": "選択を削除",
        "menu_clear_list": "一覧をクリア",
        "menu_clear_log": "ログをクリア",
        "menu_theme_dark": "ダークモード",
        "menu_theme_light": "ライトモード",
        "menu_lang_ja": "日本語",
        "menu_lang_en": "English",
        "menu_shortcuts": "ショートカット一覧",
        "menu_about_dnd": "ドラッグ&ドロップ情報",
        "menu_no_recent": "履歴はまだありません",
        "theme_label": "テーマ",
        "language_label": "言語",
        "theme_dark": "ダーク",
        "theme_light": "ライト",
        "language_japanese": "日本語",
        "language_english": "English",
        "button_toggle_theme": "切替",
        "button_toggle_language": "切替",
        "button_open_config": "config.json",
        "button_show_shortcuts": "ショートカット",
        "panel_files": "変換対象ファイル",
        "panel_settings": "変換設定",
        "panel_recent": "最近使ったファイル",
        "panel_log": "変換ログ",
        "button_add_files": "画像を追加",
        "button_remove_selected": "選択を削除",
        "button_clear_list": "一覧をクリア",
        "button_browse_output": "参照",
        "button_add_recent": "選択した履歴を追加",
        "button_clear_recent": "履歴を消去",
        "button_clear_log": "ログを消去",
        "button_start_conversion": "変換開始",
        "label_output_dir": "出力フォルダ",
        "label_output_format": "出力形式",
        "label_quality": "画質",
        "label_prefix": "接頭辞",
        "label_suffix": "接尾辞",
        "label_workers": "並列数",
        "label_resize": "リサイズ",
        "resize_original": "元サイズのまま",
        "resize_width": "幅だけ指定",
        "resize_height": "高さだけ指定",
        "resize_width_height": "幅と高さを指定",
        "label_width": "幅",
        "label_height": "高さ",
        "label_px": "px",
        "label_keep_aspect": "縦横比を維持する",
        "quality_note_lossless": "PNG は画質設定を使いません。",
        "quality_note_lossy": "JPG / WEBP の画質に使います。",
        "file_count": "対象ファイル: {count}件",
        "recent_count": "履歴: {count}件",
        "recent_empty": "履歴はまだありません。",
        "recent_missing_suffix": " [見つからない]",
        "drop_hint_enabled": "ここに画像をドロップできます。Ctrl+O でも追加できます。",
        "drop_hint_disabled": "D&D は無効です。Ctrl+O で追加してください。",
        "column_name": "ファイル名",
        "column_format": "形式",
        "column_size": "サイズ",
        "column_dimensions": "解像度",
        "column_path": "フルパス",
        "status_idle": "待機中",
        "status_ready": "準備完了",
        "status_converting": "変換中: {done} / {total}",
        "status_complete": "完了: 成功 {success}件 / 失敗 {error}件",
        "progress_detail_idle": "0 / 0",
        "progress_detail": "{done} / {total}",
        "dialog_error": "エラー",
        "dialog_info": "情報",
        "dialog_shortcuts_title": "ショートカット一覧",
        "dialog_dnd_title": "ドラッグ&ドロップ",
        "dialog_about_dnd_enabled": "この環境ではドラッグ&ドロップが有効です。",
        "dialog_about_dnd_disabled": "tkinterdnd2 が未導入のため D&D は無効です。",
        "dialog_shortcuts_body": "Ctrl+O: 画像を追加\nCtrl+Shift+O: 出力フォルダ\nCtrl+Enter: 変換開始\nDelete: 選択削除\nCtrl+L: 一覧クリア\nCtrl+Shift+L: ログクリア\nCtrl+R: 選択した履歴を追加\nCtrl+D: テーマ切替\nF2: 言語切替",
        "log_app_ready": "アプリを起動しました。",
        "log_loaded_config": "設定を読み込みました: {path}",
        "log_load_config_failed": "config.json の読み込みに失敗したため既定値で起動しました: {error}",
        "log_saved_config": "設定を保存しました: {path}",
        "log_save_config_failed": "config.json の保存に失敗しました: {error}",
        "log_drop_available": "ドラッグ&ドロップが有効です。",
        "log_drop_unavailable": "tkinterdnd2 が無いため D&D は無効です。",
        "log_added_files": "{count}件の画像を追加しました。",
        "log_duplicate_files": "重複していた {count}件 は追加しませんでした。",
        "log_unsupported_files": "未対応または対象外の入力を {count}件 スキップしました。",
        "log_folder_expanded": "フォルダから画像を {count}件 追加候補として展開しました: {name}",
        "log_no_images_in_folder": "フォルダ内に対応画像がありません: {name}",
        "log_removed_files": "{count}件の画像を一覧から削除しました。",
        "log_clear_files": "対象ファイル一覧をクリアしました。",
        "log_clear_recent": "最近使ったファイルの履歴を消去しました。",
        "log_clear_log": "ログをクリアしました。",
        "log_output_dir_set": "出力フォルダを設定しました: {path}",
        "log_start_conversion": "変換を開始しました。対象 {count}件 / 並列 {workers}スレッド",
        "log_conversion_complete": "すべての変換が完了しました。",
        "log_conversion_partial": "一部の画像でエラーが発生しました。ログを確認してください。",
        "log_select_recent_empty": "追加できる履歴がありません。",
        "log_recent_added": "履歴から {count}件 の画像を追加しました。",
        "log_language_switched": "表示言語を切り替えました。",
        "log_theme_switched": "テーマを切り替えました。",
        "log_missing_recent_file": "履歴にあるファイルが見つかりません: {path}",
        "log_open_config_failed": "config.json を開けませんでした: {error}",
        "log_selected_output_dir_invalid": "出力フォルダが存在しません。",
        "log_conversion_running": "変換実行中です。完了まで待ってください。",
        "log_file_read_failed": "画像を読み込めませんでした: {name} ({error})",
        "log_skipped_unsupported_file": "未対応の形式なので追加をスキップしました: {name}",
        "error_no_files": "画像ファイルが選択されていません。",
        "error_output_dir_required": "出力フォルダを選択してください。",
        "error_output_dir_missing": "出力フォルダが存在しません。",
        "error_invalid_output_format": "出力形式が不正です。",
        "error_width_required": "幅を入力してください。",
        "error_height_required": "高さを入力してください。",
        "error_width_integer": "幅は整数で入力してください。",
        "error_height_integer": "高さは整数で入力してください。",
        "error_width_positive": "幅は1以上で入力してください。",
        "error_height_positive": "高さは1以上で入力してください。",
        "error_quality_integer": "画質は1-100の整数で指定してください。",
        "error_quality_range": "画質は1-100の範囲で指定してください。",
        "error_invalid_affix": "{label}に使えない文字が含まれています: {chars}",
        "error_recent_selection_required": "履歴から追加する項目を選択してください。",
        "error_conversion_in_progress": "変換実行中です。完了まで待ってください。",
        "error_drop_invalid": "ドロップ内容を解析できませんでした。",
        "error_missing_width": "幅が未指定です。",
        "error_missing_height": "高さが未指定です。",
        "error_missing_width_height": "幅と高さを指定してください。",
        "error_invalid_resize_mode": "不正なリサイズ設定です。",
        "error_invalid_output_type_internal": "不正な出力形式です。",
    },
    "en": {
        "app_title": "Batch Image Converter",
        "app_subtitle": "Convert, resize, and compress images in bulk without touching the originals.",
        "menu_file": "File",
        "menu_edit": "Edit",
        "menu_view": "View",
        "menu_language": "Language",
        "menu_help": "Help",
        "menu_add_files": "Add Images",
        "menu_output_dir": "Select Output Folder",
        "menu_open_recent": "Recent Files",
        "menu_open_config": "Open config.json",
        "menu_exit": "Exit",
        "menu_remove_selected": "Remove Selected",
        "menu_clear_list": "Clear List",
        "menu_clear_log": "Clear Log",
        "menu_theme_dark": "Dark Mode",
        "menu_theme_light": "Light Mode",
        "menu_lang_ja": "Japanese",
        "menu_lang_en": "English",
        "menu_shortcuts": "Keyboard Shortcuts",
        "menu_about_dnd": "Drag and Drop",
        "menu_no_recent": "No recent files yet",
        "theme_label": "Theme",
        "language_label": "Language",
        "theme_dark": "Dark",
        "theme_light": "Light",
        "language_japanese": "Japanese",
        "language_english": "English",
        "button_toggle_theme": "Toggle",
        "button_toggle_language": "Toggle",
        "button_open_config": "config.json",
        "button_show_shortcuts": "Shortcuts",
        "panel_files": "Selected Files",
        "panel_settings": "Settings",
        "panel_recent": "Recent Files",
        "panel_log": "Conversion Log",
        "button_add_files": "Add Files",
        "button_remove_selected": "Remove Selected",
        "button_clear_list": "Clear List",
        "button_browse_output": "Browse",
        "button_add_recent": "Add Selected Recent",
        "button_clear_recent": "Clear History",
        "button_clear_log": "Clear Log",
        "button_start_conversion": "Start Conversion",
        "label_output_dir": "Output Folder",
        "label_output_format": "Output Format",
        "label_quality": "Quality",
        "label_prefix": "Prefix",
        "label_suffix": "Suffix",
        "label_workers": "Workers",
        "label_resize": "Resize",
        "resize_original": "Keep original size",
        "resize_width": "Set width only",
        "resize_height": "Set height only",
        "resize_width_height": "Set width and height",
        "label_width": "Width",
        "label_height": "Height",
        "label_px": "px",
        "label_keep_aspect": "Keep aspect ratio",
        "quality_note_lossless": "PNG ignores the quality setting.",
        "quality_note_lossy": "Used for JPG and WEBP quality.",
        "file_count": "Files: {count}",
        "recent_count": "Recent: {count}",
        "recent_empty": "No recent files yet.",
        "recent_missing_suffix": " [missing]",
        "drop_hint_enabled": "Drop image files here, or press Ctrl+O.",
        "drop_hint_disabled": "Drag and drop is disabled. Use Ctrl+O instead.",
        "column_name": "File",
        "column_format": "Format",
        "column_size": "Size",
        "column_dimensions": "Dimensions",
        "column_path": "Full Path",
        "status_idle": "Idle",
        "status_ready": "Ready",
        "status_converting": "Converting: {done} / {total}",
        "status_complete": "Done: {success} success / {error} failed",
        "progress_detail_idle": "0 / 0",
        "progress_detail": "{done} / {total}",
        "dialog_error": "Error",
        "dialog_info": "Info",
        "dialog_shortcuts_title": "Keyboard Shortcuts",
        "dialog_dnd_title": "Drag and Drop",
        "dialog_about_dnd_enabled": "Drag and drop is available in this environment.",
        "dialog_about_dnd_disabled": "Drag and drop is disabled because tkinterdnd2 is not installed.",
        "dialog_shortcuts_body": "Ctrl+O: Add files\nCtrl+Shift+O: Select output folder\nCtrl+Enter: Start conversion\nDelete: Remove selected\nCtrl+L: Clear file list\nCtrl+Shift+L: Clear log\nCtrl+R: Add selected recent files\nCtrl+D: Toggle theme\nF2: Toggle language",
        "log_app_ready": "Application started.",
        "log_loaded_config": "Loaded config: {path}",
        "log_load_config_failed": "Failed to load config.json. Started with defaults: {error}",
        "log_saved_config": "Saved config: {path}",
        "log_save_config_failed": "Failed to save config.json: {error}",
        "log_drop_available": "Drag and drop is enabled.",
        "log_drop_unavailable": "Drag and drop is disabled because tkinterdnd2 is unavailable.",
        "log_added_files": "Added {count} image file(s).",
        "log_duplicate_files": "Skipped {count} duplicate file(s).",
        "log_unsupported_files": "Skipped {count} unsupported or invalid input(s).",
        "log_folder_expanded": "Expanded folder into {count} image candidate(s): {name}",
        "log_no_images_in_folder": "No supported images found in folder: {name}",
        "log_removed_files": "Removed {count} file(s) from the list.",
        "log_clear_files": "Cleared the file list.",
        "log_clear_recent": "Cleared the recent file history.",
        "log_clear_log": "Cleared the log.",
        "log_output_dir_set": "Output folder set: {path}",
        "log_start_conversion": "Started conversion. {count} file(s) / {workers} worker(s)",
        "log_conversion_complete": "All conversions completed.",
        "log_conversion_partial": "Some images failed. Check the log.",
        "log_select_recent_empty": "There are no recent files to add.",
        "log_recent_added": "Added {count} recent file(s).",
        "log_language_switched": "Language switched.",
        "log_theme_switched": "Theme switched.",
        "log_missing_recent_file": "Recent file not found: {path}",
        "log_open_config_failed": "Failed to open config.json: {error}",
        "log_selected_output_dir_invalid": "The output folder does not exist.",
        "log_conversion_running": "A conversion is already running. Wait until it finishes.",
        "log_file_read_failed": "Failed to read image: {name} ({error})",
        "log_skipped_unsupported_file": "Skipped unsupported file: {name}",
        "error_no_files": "No image files are selected.",
        "error_output_dir_required": "Select an output folder.",
        "error_output_dir_missing": "The output folder does not exist.",
        "error_invalid_output_format": "Invalid output format.",
        "error_width_required": "Enter a width value.",
        "error_height_required": "Enter a height value.",
        "error_width_integer": "Width must be an integer.",
        "error_height_integer": "Height must be an integer.",
        "error_width_positive": "Width must be 1 or greater.",
        "error_height_positive": "Height must be 1 or greater.",
        "error_quality_integer": "Quality must be an integer from 1 to 100.",
        "error_quality_range": "Quality must be between 1 and 100.",
        "error_invalid_affix": "{label} contains invalid filename characters: {chars}",
        "error_recent_selection_required": "Select one or more recent items first.",
        "error_conversion_in_progress": "A conversion is already running. Wait until it finishes.",
        "error_drop_invalid": "Failed to parse the dropped data.",
        "error_missing_width": "Width is not set.",
        "error_missing_height": "Height is not set.",
        "error_missing_width_height": "Set both width and height.",
        "error_invalid_resize_mode": "Invalid resize mode.",
        "error_invalid_output_type_internal": "Invalid output format.",
    },
}

THEME_PALETTES = {
    "dark": {
        "app_bg": "#0b1120",
        "panel_bg": "#111827",
        "panel_alt_bg": "#0f172a",
        "field_bg": "#0b1220",
        "input_bg": "#0b1220",
        "muted_bg": "#182334",
        "border": "#243146",
        "text": "#e5eefb",
        "muted_text": "#94a3b8",
        "accent": "#38bdf8",
        "accent_hover": "#0ea5e9",
        "accent_text": "#082032",
        "success": "#22c55e",
        "warning": "#f59e0b",
        "danger": "#f87171",
        "select_bg": "#1d4ed8",
        "select_fg": "#eff6ff",
        "log_bg": "#09111f",
        "log_info": "#7dd3fc",
        "log_success": "#86efac",
        "log_error": "#fca5a5",
        "tree_heading_bg": "#162033",
    },
    "light": {
        "app_bg": "#e6eef7",
        "panel_bg": "#ffffff",
        "panel_alt_bg": "#f8fbff",
        "field_bg": "#ffffff",
        "input_bg": "#ffffff",
        "muted_bg": "#eef3fa",
        "border": "#cdd8e5",
        "text": "#102033",
        "muted_text": "#54657a",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "accent_text": "#ffffff",
        "success": "#16a34a",
        "warning": "#d97706",
        "danger": "#dc2626",
        "select_bg": "#dbeafe",
        "select_fg": "#0f172a",
        "log_bg": "#f8fbff",
        "log_info": "#1d4ed8",
        "log_success": "#15803d",
        "log_error": "#b91c1c",
        "tree_heading_bg": "#edf4fb",
    },
}


def app_resource_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


def runtime_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def asset_path(*parts: str) -> Path:
    return app_resource_root().joinpath("assets", *parts)


def config_path() -> Path:
    return runtime_root() / "config.json"


@dataclass(frozen=True)
class ImageItem:
    path: Path
    width: int
    height: int
    format_name: str
    mode: str
    file_size: int


@dataclass(frozen=True)
class ConversionOptions:
    output_dir: Path
    output_format: str
    resize_mode: str
    width: Optional[int]
    height: Optional[int]
    keep_aspect_ratio: bool
    quality: int
    prefix: str
    suffix: str


@dataclass(frozen=True)
class ConversionResult:
    source_path: Path
    output_path: Optional[Path]
    success: bool
    message: str
    output_size: Optional[tuple[int, int]]


@dataclass
class AppConfig:
    language: str = "ja"
    theme: str = "dark"
    output_dir: str = ""
    output_format: str = "jpg"
    resize_mode: str = RESIZE_MODE_ORIGINAL
    width: str = ""
    height: str = ""
    keep_aspect_ratio: bool = True
    quality: int = 85
    prefix: str = ""
    suffix: str = ""
    recent_files: list[str] = field(default_factory=list)
    last_open_dir: str = ""
    window_width: int = DEFAULT_WINDOW_WIDTH
    window_height: int = DEFAULT_WINDOW_HEIGHT
    max_workers: int = DEFAULT_MAX_WORKERS

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        config = cls()
        config.language = str(data.get("language", config.language)).lower()
        if config.language not in TRANSLATIONS:
            config.language = "ja"

        config.theme = str(data.get("theme", config.theme)).lower()
        if config.theme not in THEME_PALETTES:
            config.theme = "dark"

        config.output_dir = str(data.get("output_dir", config.output_dir))
        config.output_format = str(data.get("output_format", config.output_format)).lower()
        if config.output_format not in OUTPUT_FORMAT_MAP:
            config.output_format = "jpg"

        config.resize_mode = str(data.get("resize_mode", config.resize_mode))
        if config.resize_mode not in {RESIZE_MODE_ORIGINAL, RESIZE_MODE_WIDTH, RESIZE_MODE_HEIGHT, RESIZE_MODE_WIDTH_HEIGHT}:
            config.resize_mode = RESIZE_MODE_ORIGINAL

        config.width = str(data.get("width", config.width))
        config.height = str(data.get("height", config.height))
        config.keep_aspect_ratio = bool(data.get("keep_aspect_ratio", config.keep_aspect_ratio))

        try:
            quality = int(data.get("quality", config.quality))
        except (TypeError, ValueError):
            quality = config.quality
        config.quality = min(100, max(1, quality))

        config.prefix = str(data.get("prefix", config.prefix))
        config.suffix = str(data.get("suffix", config.suffix))

        recent_files = data.get("recent_files", [])
        if isinstance(recent_files, list):
            config.recent_files = dedupe_preserve_order([str(item) for item in recent_files if str(item).strip()])[:MAX_RECENT_FILES]

        config.last_open_dir = str(data.get("last_open_dir", config.last_open_dir))

        try:
            config.window_width = max(1120, int(data.get("window_width", config.window_width)))
        except (TypeError, ValueError):
            config.window_width = DEFAULT_WINDOW_WIDTH
        try:
            config.window_height = max(760, int(data.get("window_height", config.window_height)))
        except (TypeError, ValueError):
            config.window_height = DEFAULT_WINDOW_HEIGHT
        try:
            config.max_workers = max(1, min(16, int(data.get("max_workers", config.max_workers))))
        except (TypeError, ValueError):
            config.max_workers = DEFAULT_MAX_WORKERS

        return config


class ConfigManager:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.last_error: Optional[str] = None

    def load(self) -> AppConfig:
        self.last_error = None
        if not self.path.exists():
            return AppConfig()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("config root must be an object")
            return AppConfig.from_dict(data)
        except Exception as exc:
            self.last_error = str(exc)
            return AppConfig()

    def save(self, config: AppConfig) -> bool:
        self.last_error = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(asdict(config), ensure_ascii=False, indent=2), encoding="utf-8")
            return True
        except Exception as exc:
            self.last_error = str(exc)
            return False


def dedupe_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for value in values:
        if value not in seen:
            unique.append(value)
            seen.add(value)
    return unique


def is_supported_image_file(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_INPUT_SUFFIXES


def format_bytes(byte_size: int) -> str:
    units = ["B", "KB", "MB", "GB"]
    size = float(byte_size)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} {unit}"
        size /= 1024
    return f"{int(byte_size)} B"


def format_dimensions(width: int, height: int) -> str:
    return f"{width} x {height}"


def normalize_for_metadata(image: Image.Image) -> Image.Image:
    normalized = ImageOps.exif_transpose(image)
    if normalized.mode == "P" and ("transparency" in image.info or "transparency" in normalized.info):
        return normalized.convert("RGBA")
    return normalized


def read_image_metadata(path: Path) -> ImageItem:
    with Image.open(path) as image:
        normalized = normalize_for_metadata(image)
        return ImageItem(
            path=path,
            width=normalized.width,
            height=normalized.height,
            format_name=(image.format or path.suffix.replace(".", "").upper()),
            mode=normalized.mode,
            file_size=path.stat().st_size,
        )


def calculate_target_size(original_width: int, original_height: int, options: ConversionOptions) -> tuple[int, int]:
    if options.resize_mode == RESIZE_MODE_ORIGINAL:
        return original_width, original_height

    if options.resize_mode == RESIZE_MODE_WIDTH:
        if options.width is None:
            raise ValueError("missing_width")
        target_width = options.width
        if options.keep_aspect_ratio:
            target_height = max(1, round(original_height * (target_width / original_width)))
        else:
            target_height = original_height
        return target_width, target_height

    if options.resize_mode == RESIZE_MODE_HEIGHT:
        if options.height is None:
            raise ValueError("missing_height")
        target_height = options.height
        if options.keep_aspect_ratio:
            target_width = max(1, round(original_width * (target_height / original_height)))
        else:
            target_width = original_width
        return target_width, target_height

    if options.resize_mode == RESIZE_MODE_WIDTH_HEIGHT:
        if options.width is None or options.height is None:
            raise ValueError("missing_width_height")
        if options.keep_aspect_ratio:
            scale = min(options.width / original_width, options.height / original_height)
            target_width = max(1, round(original_width * scale))
            target_height = max(1, round(original_height * scale))
        else:
            target_width = options.width
            target_height = options.height
        return target_width, target_height

    raise ValueError("invalid_resize_mode")


def ensure_unique_output_path(output_dir: Path, base_name: str, extension: str) -> Path:
    candidate = output_dir / f"{base_name}{extension}"
    counter = 1
    while candidate.exists():
        candidate = output_dir / f"{base_name}_{counter}{extension}"
        counter += 1
    return candidate


def prepare_image_for_save(image: Image.Image, output_format: str) -> Image.Image:
    has_alpha = "A" in image.getbands()

    if output_format == "jpg":
        if has_alpha:
            background = Image.new("RGB", image.size, (255, 255, 255))
            rgba_image = image.convert("RGBA")
            background.paste(rgba_image, mask=rgba_image.getchannel("A"))
            return background
        if image.mode != "RGB":
            return image.convert("RGB")
        return image

    if output_format == "webp":
        if has_alpha:
            return image.convert("RGBA")
        if image.mode not in {"RGB", "RGBA"}:
            return image.convert("RGB")
        return image

    if output_format == "png":
        if image.mode in {"1", "L", "LA", "P", "RGB", "RGBA"}:
            return image
        if has_alpha:
            return image.convert("RGBA")
        return image.convert("RGB")

    raise ValueError("invalid_output_format")


def build_save_kwargs(image: Image.Image, output_format: str, quality: int) -> dict:
    save_kwargs: dict = {"format": OUTPUT_FORMAT_MAP[output_format]}
    if "icc_profile" in image.info:
        save_kwargs["icc_profile"] = image.info["icc_profile"]
    if output_format == "png":
        save_kwargs["optimize"] = True
    elif output_format == "jpg":
        save_kwargs["quality"] = quality
        save_kwargs["optimize"] = True
    elif output_format == "webp":
        save_kwargs["quality"] = quality
        save_kwargs["method"] = 6
    return save_kwargs


def convert_single_image(source_path: Path, options: ConversionOptions) -> ConversionResult:
    try:
        with Image.open(source_path) as source_image:
            working_image = normalize_for_metadata(source_image)
            target_size = calculate_target_size(working_image.width, working_image.height, options)
            if target_size != working_image.size:
                working_image = working_image.resize(target_size, RESAMPLE_LANCZOS)

            prepared_image = prepare_image_for_save(working_image, options.output_format)
            extension = OUTPUT_EXTENSION_MAP[options.output_format]
            base_name = f"{options.prefix}{source_path.stem}{options.suffix}"
            output_path = ensure_unique_output_path(options.output_dir, base_name, extension)
            save_kwargs = build_save_kwargs(prepared_image, options.output_format, options.quality)
            prepared_image.save(output_path, **save_kwargs)

        message = f"{source_path.name} -> {output_path.name} ({format_dimensions(*target_size)})"
        return ConversionResult(
            source_path=source_path,
            output_path=output_path,
            success=True,
            message=message,
            output_size=target_size,
        )
    except Exception as exc:
        return ConversionResult(
            source_path=source_path,
            output_path=None,
            success=False,
            message=f"{source_path.name}: {exc}",
            output_size=None,
        )


class ImageConverterApp(BaseTk):
    def __init__(self) -> None:
        super().__init__()
        self.config_manager = ConfigManager(config_path())
        self.app_config = self.config_manager.load()

        self.file_items: dict[str, ImageItem] = {}
        self.recent_files: list[str] = list(self.app_config.recent_files)
        self.result_queue: queue.Queue = queue.Queue()
        self.worker_thread: Optional[threading.Thread] = None
        self.worker_count = 0
        self._save_after_id: Optional[str] = None
        self._suspend_persistence = True
        self._save_error_reported = False
        self.icon_image: Optional[tk.PhotoImage] = None

        self.language_var = tk.StringVar(value=self.app_config.language)
        self.theme_var = tk.StringVar(value=self.app_config.theme)
        self.output_dir_var = tk.StringVar(value=self.app_config.output_dir)
        self.output_format_var = tk.StringVar(value=self.app_config.output_format)
        self.resize_mode_var = tk.StringVar(value=self.app_config.resize_mode)
        self.keep_aspect_var = tk.BooleanVar(value=self.app_config.keep_aspect_ratio)
        self.width_var = tk.StringVar(value=self.app_config.width)
        self.height_var = tk.StringVar(value=self.app_config.height)
        self.quality_var = tk.IntVar(value=self.app_config.quality)
        self.prefix_var = tk.StringVar(value=self.app_config.prefix)
        self.suffix_var = tk.StringVar(value=self.app_config.suffix)
        self.file_count_var = tk.StringVar()
        self.recent_count_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress_detail_var = tk.StringVar()
        self.progress_percent_var = tk.StringVar(value="0%")
        self.quality_note_var = tk.StringVar()
        self.drop_hint_var = tk.StringVar()

        self.style = ttk.Style(self)
        self.geometry(f"{self.app_config.window_width}x{self.app_config.window_height}")
        self.minsize(1160, 780)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self._apply_icon()
        self._build_ui()
        self._build_menus()
        self._configure_tree_columns()
        self._bind_shortcuts()
        self._bind_variable_traces()
        self._register_drop_targets()
        self._refresh_texts()
        self._apply_theme()
        self._update_resize_inputs()
        self._update_quality_state()
        self._refresh_recent_views()

        self._suspend_persistence = False
        self._update_file_count()
        self._set_idle_status()
        self._log(self.tr("log_app_ready"), "INFO")

        if self.config_manager.last_error:
            self._log(self.tr("log_load_config_failed", error=self.config_manager.last_error), "ERROR")
        else:
            self._log(self.tr("log_loaded_config", path=str(self.config_manager.path)), "INFO")

        if DND_AVAILABLE:
            self._log(self.tr("log_drop_available"), "INFO")
        else:
            self._log(self.tr("log_drop_unavailable"), "ERROR")

        if not self.config_manager.path.exists():
            self._save_config_now(silent=True)

    def tr(self, key: str, **kwargs: object) -> str:
        language = self.language_var.get()
        translations = TRANSLATIONS.get(language, TRANSLATIONS["ja"])
        template = translations.get(key, key)
        return template.format(**kwargs)

    def _build_ui(self) -> None:
        self.configure(bg=THEME_PALETTES[self.theme_var.get()]["app_bg"])
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.root_frame = ttk.Frame(self, style="App.TFrame", padding=18)
        self.root_frame.grid(row=0, column=0, sticky="nsew")
        self.root_frame.columnconfigure(0, weight=1)
        self.root_frame.rowconfigure(1, weight=1)
        self.root_frame.rowconfigure(2, weight=1)

        self.header_frame = ttk.Frame(self.root_frame, style="App.TFrame")
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.header_frame.columnconfigure(0, weight=1)

        title_block = ttk.Frame(self.header_frame, style="App.TFrame")
        title_block.grid(row=0, column=0, sticky="w")
        self.title_label = ttk.Label(title_block, style="Title.TLabel")
        self.title_label.grid(row=0, column=0, sticky="w")
        self.subtitle_label = ttk.Label(title_block, style="Subtitle.TLabel")
        self.subtitle_label.grid(row=1, column=0, sticky="w", pady=(6, 0))

        control_block = ttk.Frame(self.header_frame, style="App.TFrame")
        control_block.grid(row=0, column=1, sticky="e")
        control_block.columnconfigure(1, weight=0)
        control_block.columnconfigure(3, weight=0)

        self.theme_label = ttk.Label(control_block, style="Muted.TLabel")
        self.theme_label.grid(row=0, column=0, sticky="e", padx=(0, 8))
        self.theme_button = ttk.Button(control_block, style="Secondary.TButton", command=self.toggle_theme)
        self.theme_button.grid(row=0, column=1, sticky="ew", padx=(0, 16))

        self.language_label = ttk.Label(control_block, style="Muted.TLabel")
        self.language_label.grid(row=0, column=2, sticky="e", padx=(0, 8))
        self.language_button = ttk.Button(control_block, style="Secondary.TButton", command=self.toggle_language)
        self.language_button.grid(row=0, column=3, sticky="ew", padx=(0, 16))

        self.config_button = ttk.Button(control_block, style="Secondary.TButton", command=self.open_config_file)
        self.config_button.grid(row=0, column=4, sticky="ew", padx=(0, 8))
        self.shortcuts_button = ttk.Button(control_block, style="Secondary.TButton", command=self.show_shortcuts)
        self.shortcuts_button.grid(row=0, column=5, sticky="ew")

        self.content_frame = ttk.Frame(self.root_frame, style="App.TFrame")
        self.content_frame.grid(row=1, column=0, sticky="nsew")
        self.content_frame.columnconfigure(0, weight=5)
        self.content_frame.columnconfigure(1, weight=4)
        self.content_frame.rowconfigure(0, weight=1)

        self._build_file_panel(self.content_frame)
        self._build_settings_panel(self.content_frame)
        self._build_log_panel(self.root_frame)

    def _build_file_panel(self, parent: ttk.Frame) -> None:
        self.file_frame = ttk.LabelFrame(parent, style="Card.TLabelframe", padding=14)
        self.file_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.file_frame.columnconfigure(0, weight=1)
        self.file_frame.rowconfigure(2, weight=1)

        header = ttk.Frame(self.file_frame, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        header.columnconfigure(0, weight=1)

        count_block = ttk.Frame(header, style="Card.TFrame")
        count_block.grid(row=0, column=0, sticky="w")
        self.file_count_label = ttk.Label(count_block, style="Section.TLabel", textvariable=self.file_count_var)
        self.file_count_label.grid(row=0, column=0, sticky="w")
        self.drop_hint_label = ttk.Label(count_block, style="Muted.TLabel", textvariable=self.drop_hint_var)
        self.drop_hint_label.grid(row=1, column=0, sticky="w", pady=(6, 0))

        button_block = ttk.Frame(header, style="Card.TFrame")
        button_block.grid(row=0, column=1, sticky="e")
        self.add_files_button = ttk.Button(button_block, style="Secondary.TButton", command=self.add_files)
        self.add_files_button.grid(row=0, column=0, padx=(0, 8))
        self.remove_files_button = ttk.Button(button_block, style="Secondary.TButton", command=self.remove_selected_files)
        self.remove_files_button.grid(row=0, column=1, padx=(0, 8))
        self.clear_files_button = ttk.Button(button_block, style="Danger.TButton", command=self.clear_files)
        self.clear_files_button.grid(row=0, column=2)

        self.drop_zone = ttk.Frame(self.file_frame, style="Drop.TFrame", padding=8)
        self.drop_zone.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.drop_zone.columnconfigure(0, weight=1)
        self.drop_zone_label = ttk.Label(self.drop_zone, style="Drop.TLabel", textvariable=self.drop_hint_var)
        self.drop_zone_label.grid(row=0, column=0, sticky="w")

        tree_frame = ttk.Frame(self.file_frame, style="Card.TFrame")
        tree_frame.grid(row=2, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        columns = ("name", "format", "size", "dimensions", "path")
        self.file_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="extended")
        self.file_tree.grid(row=0, column=0, sticky="nsew")

        tree_scroll_y = ttk.Scrollbar(tree_frame, orient="vertical", command=self.file_tree.yview)
        tree_scroll_y.grid(row=0, column=1, sticky="ns")
        tree_scroll_x = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.file_tree.xview)
        tree_scroll_x.grid(row=1, column=0, sticky="ew")
        self.file_tree.configure(yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)

    def _build_settings_panel(self, parent: ttk.Frame) -> None:
        self.settings_frame = ttk.LabelFrame(parent, style="Card.TLabelframe", padding=14)
        self.settings_frame.grid(row=0, column=1, sticky="nsew")
        self.settings_frame.columnconfigure(1, weight=1)
        self.settings_frame.rowconfigure(6, weight=1)

        self.output_dir_label = ttk.Label(self.settings_frame, style="Label.TLabel")
        self.output_dir_label.grid(row=0, column=0, sticky="w", pady=(0, 10))
        self.output_dir_entry = ttk.Entry(self.settings_frame, textvariable=self.output_dir_var, style="Field.TEntry")
        self.output_dir_entry.grid(row=0, column=1, sticky="ew", pady=(0, 10))
        self.output_dir_button = ttk.Button(self.settings_frame, style="Secondary.TButton", command=self.choose_output_directory)
        self.output_dir_button.grid(row=0, column=2, padx=(10, 0), pady=(0, 10))

        self.output_format_label = ttk.Label(self.settings_frame, style="Label.TLabel")
        self.output_format_label.grid(row=1, column=0, sticky="w", pady=(0, 10))
        self.output_format_combo = ttk.Combobox(
            self.settings_frame,
            textvariable=self.output_format_var,
            values=["png", "jpg", "webp"],
            state="readonly",
            width=12,
        )
        self.output_format_combo.grid(row=1, column=1, sticky="w", pady=(0, 10))

        self.resize_frame = ttk.LabelFrame(self.settings_frame, style="Card.TLabelframe", padding=12)
        self.resize_frame.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        self.resize_frame.columnconfigure(1, weight=1)
        self.resize_frame.columnconfigure(3, weight=1)

        self.resize_original_radio = ttk.Radiobutton(self.resize_frame, variable=self.resize_mode_var, value=RESIZE_MODE_ORIGINAL)
        self.resize_original_radio.grid(row=0, column=0, columnspan=4, sticky="w")

        self.resize_width_radio = ttk.Radiobutton(self.resize_frame, variable=self.resize_mode_var, value=RESIZE_MODE_WIDTH)
        self.resize_width_radio.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.width_label_single = ttk.Label(self.resize_frame, style="Label.TLabel")
        self.width_label_single.grid(row=1, column=1, sticky="e", pady=(8, 0))
        self.width_entry = ttk.Entry(self.resize_frame, textvariable=self.width_var, width=10, style="Field.TEntry")
        self.width_entry.grid(row=1, column=2, sticky="w", padx=(8, 0), pady=(8, 0))
        self.width_px_single = ttk.Label(self.resize_frame, style="Muted.TLabel")
        self.width_px_single.grid(row=1, column=3, sticky="w", padx=(8, 0), pady=(8, 0))

        self.resize_height_radio = ttk.Radiobutton(self.resize_frame, variable=self.resize_mode_var, value=RESIZE_MODE_HEIGHT)
        self.resize_height_radio.grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.height_label_single = ttk.Label(self.resize_frame, style="Label.TLabel")
        self.height_label_single.grid(row=2, column=1, sticky="e", pady=(8, 0))
        self.height_entry = ttk.Entry(self.resize_frame, textvariable=self.height_var, width=10, style="Field.TEntry")
        self.height_entry.grid(row=2, column=2, sticky="w", padx=(8, 0), pady=(8, 0))
        self.height_px_single = ttk.Label(self.resize_frame, style="Muted.TLabel")
        self.height_px_single.grid(row=2, column=3, sticky="w", padx=(8, 0), pady=(8, 0))

        self.resize_width_height_radio = ttk.Radiobutton(self.resize_frame, variable=self.resize_mode_var, value=RESIZE_MODE_WIDTH_HEIGHT)
        self.resize_width_height_radio.grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.width_height_row = ttk.Frame(self.resize_frame, style="Card.TFrame")
        self.width_height_row.grid(row=3, column=1, columnspan=3, sticky="w", pady=(8, 0))
        self.width_label_dual = ttk.Label(self.width_height_row, style="Label.TLabel")
        self.width_label_dual.grid(row=0, column=0, sticky="w")
        self.width_height_width_entry = ttk.Entry(self.width_height_row, textvariable=self.width_var, width=10, style="Field.TEntry")
        self.width_height_width_entry.grid(row=0, column=1, padx=(8, 12))
        self.height_label_dual = ttk.Label(self.width_height_row, style="Label.TLabel")
        self.height_label_dual.grid(row=0, column=2, sticky="w")
        self.width_height_height_entry = ttk.Entry(self.width_height_row, textvariable=self.height_var, width=10, style="Field.TEntry")
        self.width_height_height_entry.grid(row=0, column=3, padx=(8, 0))

        self.keep_aspect_check = ttk.Checkbutton(self.resize_frame, variable=self.keep_aspect_var)
        self.keep_aspect_check.grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))

        self.quality_label = ttk.Label(self.settings_frame, style="Label.TLabel")
        self.quality_label.grid(row=3, column=0, sticky="w", pady=(0, 10))
        self.quality_row = ttk.Frame(self.settings_frame, style="Card.TFrame")
        self.quality_row.grid(row=3, column=1, columnspan=2, sticky="ew", pady=(0, 10))
        self.quality_row.columnconfigure(0, weight=1)
        self.quality_scale = ttk.Scale(
            self.quality_row,
            from_=1,
            to=100,
            variable=self.quality_var,
            orient="horizontal",
            command=self._on_quality_scale,
        )
        self.quality_scale.grid(row=0, column=0, sticky="ew")
        self.quality_spinbox = ttk.Spinbox(self.quality_row, from_=1, to=100, textvariable=self.quality_var, width=6)
        self.quality_spinbox.grid(row=0, column=1, padx=(10, 0))
        self.quality_note_label = ttk.Label(self.quality_row, style="Muted.TLabel", textvariable=self.quality_note_var)
        self.quality_note_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        self.prefix_label = ttk.Label(self.settings_frame, style="Label.TLabel")
        self.prefix_label.grid(row=4, column=0, sticky="w", pady=(0, 10))
        self.prefix_entry = ttk.Entry(self.settings_frame, textvariable=self.prefix_var, style="Field.TEntry")
        self.prefix_entry.grid(row=4, column=1, columnspan=2, sticky="ew", pady=(0, 10))

        self.suffix_label = ttk.Label(self.settings_frame, style="Label.TLabel")
        self.suffix_label.grid(row=5, column=0, sticky="w", pady=(0, 10))
        self.suffix_entry = ttk.Entry(self.settings_frame, textvariable=self.suffix_var, style="Field.TEntry")
        self.suffix_entry.grid(row=5, column=1, columnspan=2, sticky="ew", pady=(0, 10))

        self.recent_frame = ttk.LabelFrame(self.settings_frame, style="Card.TLabelframe", padding=12)
        self.recent_frame.grid(row=6, column=0, columnspan=3, sticky="nsew", pady=(0, 10))
        self.recent_frame.columnconfigure(0, weight=1)
        self.recent_frame.rowconfigure(1, weight=1)

        self.recent_count_label = ttk.Label(self.recent_frame, style="Section.TLabel", textvariable=self.recent_count_var)
        self.recent_count_label.grid(row=0, column=0, sticky="w", pady=(0, 8))

        recent_list_frame = ttk.Frame(self.recent_frame, style="Card.TFrame")
        recent_list_frame.grid(row=1, column=0, sticky="nsew")
        recent_list_frame.columnconfigure(0, weight=1)
        recent_list_frame.rowconfigure(0, weight=1)
        self.recent_listbox = tk.Listbox(recent_list_frame, height=6, activestyle="none", selectmode="extended")
        self.recent_listbox.grid(row=0, column=0, sticky="nsew")
        recent_scroll = ttk.Scrollbar(recent_list_frame, orient="vertical", command=self.recent_listbox.yview)
        recent_scroll.grid(row=0, column=1, sticky="ns")
        self.recent_listbox.configure(yscrollcommand=recent_scroll.set)

        recent_buttons = ttk.Frame(self.recent_frame, style="Card.TFrame")
        recent_buttons.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        recent_buttons.columnconfigure(0, weight=1)
        recent_buttons.columnconfigure(1, weight=1)
        self.add_recent_button = ttk.Button(recent_buttons, style="Secondary.TButton", command=self.add_selected_recent_files)
        self.add_recent_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.clear_recent_button = ttk.Button(recent_buttons, style="Danger.TButton", command=self.clear_recent_history)
        self.clear_recent_button.grid(row=0, column=1, sticky="ew")

        self.progress_frame = ttk.Frame(self.settings_frame, style="Card.TFrame")
        self.progress_frame.grid(row=7, column=0, columnspan=3, sticky="ew")
        self.progress_frame.columnconfigure(0, weight=1)
        self.progress_bar = ttk.Progressbar(self.progress_frame, variable=self.progress_var, maximum=100, style="Accent.Horizontal.TProgressbar")
        self.progress_bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.status_label = ttk.Label(self.progress_frame, style="Section.TLabel", textvariable=self.status_var)
        self.status_label.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.progress_detail_label = ttk.Label(self.progress_frame, style="Muted.TLabel", textvariable=self.progress_detail_var)
        self.progress_detail_label.grid(row=1, column=1, sticky="e", pady=(8, 0))
        self.progress_percent_label = ttk.Label(self.progress_frame, style="Muted.TLabel", textvariable=self.progress_percent_var)
        self.progress_percent_label.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.convert_button = ttk.Button(self.progress_frame, style="Accent.TButton", command=self.start_conversion)
        self.convert_button.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(12, 0))

    def _build_log_panel(self, parent: ttk.Frame) -> None:
        self.log_frame = ttk.LabelFrame(parent, style="Card.TLabelframe", padding=14)
        self.log_frame.grid(row=2, column=0, sticky="nsew", pady=(14, 0))
        self.log_frame.columnconfigure(0, weight=1)
        self.log_frame.rowconfigure(1, weight=1)

        header = ttk.Frame(self.log_frame, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        header.columnconfigure(0, weight=1)
        self.log_title_label = ttk.Label(header, style="Section.TLabel")
        self.log_title_label.grid(row=0, column=0, sticky="w")
        self.clear_log_button = ttk.Button(header, style="Secondary.TButton", command=self.clear_log)
        self.clear_log_button.grid(row=0, column=1, sticky="e")

        self.log_text = ScrolledText(self.log_frame, wrap="word", height=12, state="disabled", relief="flat", borderwidth=0)
        self.log_text.grid(row=1, column=0, sticky="nsew")

    def _build_menus(self) -> None:
        self.menu_bar = tk.Menu(self)
        self.config(menu=self.menu_bar)
        self._refresh_menus()

    def _refresh_menus(self) -> None:
        self.menu_bar.delete(0, "end")
        self.file_menu = tk.Menu(self.menu_bar, tearoff=False)
        self.edit_menu = tk.Menu(self.menu_bar, tearoff=False)
        self.view_menu = tk.Menu(self.menu_bar, tearoff=False)
        self.language_menu = tk.Menu(self.menu_bar, tearoff=False)
        self.help_menu = tk.Menu(self.menu_bar, tearoff=False)
        self.recent_menu = tk.Menu(self.file_menu, tearoff=False)

        self.menu_bar.add_cascade(label=self.tr("menu_file"), menu=self.file_menu)
        self.menu_bar.add_cascade(label=self.tr("menu_edit"), menu=self.edit_menu)
        self.menu_bar.add_cascade(label=self.tr("menu_view"), menu=self.view_menu)
        self.menu_bar.add_cascade(label=self.tr("menu_language"), menu=self.language_menu)
        self.menu_bar.add_cascade(label=self.tr("menu_help"), menu=self.help_menu)

        self.file_menu.delete(0, "end")
        self.file_menu.add_command(label=self.tr("menu_add_files"), accelerator="Ctrl+O", command=self.add_files)
        self.file_menu.add_command(label=self.tr("menu_output_dir"), accelerator="Ctrl+Shift+O", command=self.choose_output_directory)
        self.file_menu.add_cascade(label=self.tr("menu_open_recent"), menu=self.recent_menu)
        self.file_menu.add_separator()
        self.file_menu.add_command(label=self.tr("menu_open_config"), command=self.open_config_file)
        self.file_menu.add_separator()
        self.file_menu.add_command(label=self.tr("menu_exit"), command=self.on_close)

        self.edit_menu.delete(0, "end")
        self.edit_menu.add_command(label=self.tr("menu_remove_selected"), accelerator="Delete", command=self.remove_selected_files)
        self.edit_menu.add_command(label=self.tr("menu_clear_list"), accelerator="Ctrl+L", command=self.clear_files)
        self.edit_menu.add_command(label=self.tr("menu_clear_log"), accelerator="Ctrl+Shift+L", command=self.clear_log)

        self.view_menu.delete(0, "end")
        self.view_menu.add_command(label=self.tr("menu_theme_dark"), command=lambda: self.set_theme("dark"))
        self.view_menu.add_command(label=self.tr("menu_theme_light"), command=lambda: self.set_theme("light"))

        self.language_menu.delete(0, "end")
        self.language_menu.add_command(label=self.tr("menu_lang_ja"), command=lambda: self.set_language("ja"))
        self.language_menu.add_command(label=self.tr("menu_lang_en"), command=lambda: self.set_language("en"))

        self.help_menu.delete(0, "end")
        self.help_menu.add_command(label=self.tr("menu_shortcuts"), command=self.show_shortcuts)
        self.help_menu.add_command(label=self.tr("menu_about_dnd"), command=self.show_dnd_info)

        self._refresh_recent_menu()

    def _refresh_recent_menu(self) -> None:
        self.recent_menu.delete(0, "end")
        if not self.recent_files:
            self.recent_menu.add_command(label=self.tr("menu_no_recent"), state="disabled")
            return

        for path_text in self.recent_files:
            path = Path(path_text)
            label = path.name or path_text
            if not path.exists():
                label += self.tr("recent_missing_suffix")
            self.recent_menu.add_command(label=label, command=lambda value=path_text: self.add_recent_file_by_path(value))

    def _configure_tree_columns(self) -> None:
        self.file_tree.column("name", width=190, anchor="w")
        self.file_tree.column("format", width=90, anchor="center")
        self.file_tree.column("size", width=100, anchor="e")
        self.file_tree.column("dimensions", width=130, anchor="center")
        self.file_tree.column("path", width=520, anchor="w")

    def _bind_shortcuts(self) -> None:
        self.bind_all("<Control-o>", lambda event: self._shortcut(self.add_files))
        self.bind_all("<Control-O>", lambda event: self._shortcut(self.add_files))
        self.bind_all("<Control-Shift-O>", lambda event: self._shortcut(self.choose_output_directory))
        self.bind_all("<Control-Return>", lambda event: self._shortcut(self.start_conversion))
        self.bind_all("<Delete>", lambda event: self._shortcut(self.remove_selected_files))
        self.bind_all("<Control-l>", lambda event: self._shortcut(self.clear_files))
        self.bind_all("<Control-L>", lambda event: self._shortcut(self.clear_files))
        self.bind_all("<Control-Shift-L>", lambda event: self._shortcut(self.clear_log))
        self.bind_all("<Control-r>", lambda event: self._shortcut(self.add_selected_recent_files))
        self.bind_all("<Control-R>", lambda event: self._shortcut(self.add_selected_recent_files))
        self.bind_all("<Control-d>", lambda event: self._shortcut(self.toggle_theme))
        self.bind_all("<Control-D>", lambda event: self._shortcut(self.toggle_theme))
        self.bind_all("<F2>", lambda event: self._shortcut(self.toggle_language))
        self.recent_listbox.bind("<Double-Button-1>", lambda event: self.add_selected_recent_files())

    def _bind_variable_traces(self) -> None:
        tracked_vars = [
            self.output_dir_var,
            self.output_format_var,
            self.resize_mode_var,
            self.keep_aspect_var,
            self.width_var,
            self.height_var,
            self.quality_var,
            self.prefix_var,
            self.suffix_var,
        ]
        for variable in tracked_vars:
            variable.trace_add("write", self._on_generic_state_change)

        self.output_format_var.trace_add("write", self._on_output_format_change)
        self.resize_mode_var.trace_add("write", self._on_resize_mode_change)

    def _register_drop_targets(self) -> None:
        if not DND_AVAILABLE:
            return

        for widget in (self.file_tree, self.drop_zone, self.drop_zone_label):
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self._handle_drop)

    def _apply_icon(self) -> None:
        png_icon = asset_path("app_icon.png")
        ico_icon = asset_path("app_icon.ico")

        if png_icon.exists():
            try:
                self.icon_image = tk.PhotoImage(file=str(png_icon))
                self.iconphoto(True, self.icon_image)
            except Exception:
                self.icon_image = None

        if sys.platform.startswith("win") and ico_icon.exists():
            try:
                self.iconbitmap(default=str(ico_icon))
            except Exception:
                pass

    def _apply_theme(self) -> None:
        palette = THEME_PALETTES[self.theme_var.get()]
        self.configure(bg=palette["app_bg"])
        self.style.theme_use("clam")

        self.style.configure(".", background=palette["panel_bg"], foreground=palette["text"])
        self.style.configure("App.TFrame", background=palette["app_bg"])
        self.style.configure("Card.TFrame", background=palette["panel_bg"])
        self.style.configure(
            "Card.TLabelframe",
            background=palette["panel_bg"],
            bordercolor=palette["border"],
            relief="solid",
            borderwidth=1,
        )
        self.style.configure("Card.TLabelframe.Label", background=palette["panel_bg"], foreground=palette["text"], font=("Segoe UI", 11, "bold"))
        self.style.configure("Title.TLabel", background=palette["app_bg"], foreground=palette["text"], font=("Segoe UI Semibold", 20, "bold"))
        self.style.configure("Subtitle.TLabel", background=palette["app_bg"], foreground=palette["muted_text"], font=("Segoe UI", 10))
        self.style.configure("Section.TLabel", background=palette["panel_bg"], foreground=palette["text"], font=("Segoe UI Semibold", 10, "bold"))
        self.style.configure("Label.TLabel", background=palette["panel_bg"], foreground=palette["text"], font=("Segoe UI", 10))
        self.style.configure("Muted.TLabel", background=palette["panel_bg"], foreground=palette["muted_text"], font=("Segoe UI", 9))
        self.style.configure("Drop.TFrame", background=palette["panel_alt_bg"], bordercolor=palette["border"], relief="solid", borderwidth=1)
        self.style.configure("Drop.TLabel", background=palette["panel_alt_bg"], foreground=palette["muted_text"], font=("Segoe UI", 9))

        self.style.configure(
            "Field.TEntry",
            fieldbackground=palette["field_bg"],
            foreground=palette["text"],
            insertcolor=palette["text"],
            bordercolor=palette["border"],
        )
        self.style.configure(
            "TCombobox",
            fieldbackground=palette["field_bg"],
            background=palette["field_bg"],
            foreground=palette["text"],
            arrowcolor=palette["text"],
            bordercolor=palette["border"],
        )
        self.style.map(
            "TCombobox",
            fieldbackground=[("readonly", palette["field_bg"])],
            foreground=[("readonly", palette["text"])],
            selectbackground=[("readonly", palette["select_bg"])],
            selectforeground=[("readonly", palette["select_fg"])],
        )

        self.style.configure(
            "Secondary.TButton",
            background=palette["muted_bg"],
            foreground=palette["text"],
            bordercolor=palette["border"],
            padding=(12, 8),
            focusthickness=0,
        )
        self.style.map(
            "Secondary.TButton",
            background=[("active", palette["border"])],
            foreground=[("disabled", palette["muted_text"])],
        )
        self.style.configure(
            "Accent.TButton",
            background=palette["accent"],
            foreground=palette["accent_text"],
            bordercolor=palette["accent"],
            padding=(12, 10),
            focusthickness=0,
        )
        self.style.map(
            "Accent.TButton",
            background=[("active", palette["accent_hover"])],
            foreground=[("disabled", palette["muted_text"])],
        )
        self.style.configure(
            "Danger.TButton",
            background=palette["danger"],
            foreground="#ffffff",
            bordercolor=palette["danger"],
            padding=(12, 8),
            focusthickness=0,
        )
        self.style.map("Danger.TButton", background=[("active", palette["danger"])], foreground=[("disabled", palette["muted_text"])])

        self.style.configure("TRadiobutton", background=palette["panel_bg"], foreground=palette["text"])
        self.style.configure("TCheckbutton", background=palette["panel_bg"], foreground=palette["text"])
        self.style.configure("TScrollbar", background=palette["panel_bg"], troughcolor=palette["panel_alt_bg"], bordercolor=palette["border"])
        self.style.configure("Accent.Horizontal.TProgressbar", troughcolor=palette["panel_alt_bg"], background=palette["accent"], bordercolor=palette["border"])
        self.style.configure(
            "Treeview",
            background=palette["field_bg"],
            fieldbackground=palette["field_bg"],
            foreground=palette["text"],
            rowheight=30,
            bordercolor=palette["border"],
        )
        self.style.map("Treeview", background=[("selected", palette["select_bg"])], foreground=[("selected", palette["select_fg"])])
        self.style.configure(
            "Treeview.Heading",
            background=palette["tree_heading_bg"],
            foreground=palette["text"],
            relief="flat",
            bordercolor=palette["border"],
            font=("Segoe UI Semibold", 10, "bold"),
        )
        self.style.map("Treeview.Heading", background=[("active", palette["muted_bg"])])

        self.log_text.configure(
            background=palette["log_bg"],
            foreground=palette["text"],
            insertbackground=palette["text"],
            selectbackground=palette["select_bg"],
            selectforeground=palette["select_fg"],
        )
        self.log_text.tag_configure("INFO", foreground=palette["log_info"])
        self.log_text.tag_configure("SUCCESS", foreground=palette["log_success"])
        self.log_text.tag_configure("ERROR", foreground=palette["log_error"])

        self.recent_listbox.configure(
            background=palette["field_bg"],
            foreground=palette["text"],
            selectbackground=palette["select_bg"],
            selectforeground=palette["select_fg"],
            highlightthickness=1,
            highlightbackground=palette["border"],
            highlightcolor=palette["accent"],
            bd=0,
        )

    def _refresh_texts(self) -> None:
        self.title(self.tr("app_title"))
        self.title_label.configure(text=self.tr("app_title"))
        self.subtitle_label.configure(text=self.tr("app_subtitle"))
        self.drop_hint_var.set(self.tr("drop_hint_enabled") if DND_AVAILABLE else self.tr("drop_hint_disabled"))
        self.theme_label.configure(text=self.tr("theme_label"))
        self.language_label.configure(text=self.tr("language_label"))
        self.theme_button.configure(text=self.tr("theme_dark") if self.theme_var.get() == "dark" else self.tr("theme_light"))
        self.language_button.configure(text=self.tr("language_japanese") if self.language_var.get() == "ja" else self.tr("language_english"))
        self.config_button.configure(text=self.tr("button_open_config"))
        self.shortcuts_button.configure(text=self.tr("button_show_shortcuts"))

        self.file_frame.configure(text=self.tr("panel_files"))
        self.settings_frame.configure(text=self.tr("panel_settings"))
        self.recent_frame.configure(text=self.tr("panel_recent"))
        self.log_frame.configure(text=self.tr("panel_log"))
        self.log_title_label.configure(text=self.tr("panel_log"))

        self.add_files_button.configure(text=self.tr("button_add_files"))
        self.remove_files_button.configure(text=self.tr("button_remove_selected"))
        self.clear_files_button.configure(text=self.tr("button_clear_list"))
        self.output_dir_label.configure(text=self.tr("label_output_dir"))
        self.output_dir_button.configure(text=self.tr("button_browse_output"))
        self.output_format_label.configure(text=self.tr("label_output_format"))
        self.resize_frame.configure(text=self.tr("label_resize"))
        self.resize_original_radio.configure(text=self.tr("resize_original"))
        self.resize_width_radio.configure(text=self.tr("resize_width"))
        self.resize_height_radio.configure(text=self.tr("resize_height"))
        self.resize_width_height_radio.configure(text=self.tr("resize_width_height"))
        self.width_label_single.configure(text=self.tr("label_width"))
        self.width_px_single.configure(text=self.tr("label_px"))
        self.height_label_single.configure(text=self.tr("label_height"))
        self.height_px_single.configure(text=self.tr("label_px"))
        self.width_label_dual.configure(text=self.tr("label_width"))
        self.height_label_dual.configure(text=self.tr("label_height"))
        self.keep_aspect_check.configure(text=self.tr("label_keep_aspect"))
        self.quality_label.configure(text=self.tr("label_quality"))
        self.prefix_label.configure(text=self.tr("label_prefix"))
        self.suffix_label.configure(text=self.tr("label_suffix"))
        self.add_recent_button.configure(text=self.tr("button_add_recent"))
        self.clear_recent_button.configure(text=self.tr("button_clear_recent"))
        self.clear_log_button.configure(text=self.tr("button_clear_log"))
        self.convert_button.configure(text=self.tr("button_start_conversion"))

        self.file_tree.heading("name", text=self.tr("column_name"))
        self.file_tree.heading("format", text=self.tr("column_format"))
        self.file_tree.heading("size", text=self.tr("column_size"))
        self.file_tree.heading("dimensions", text=self.tr("column_dimensions"))
        self.file_tree.heading("path", text=self.tr("column_path"))

        self._update_file_count()
        self._refresh_recent_views()
        self._update_quality_state()
        self._refresh_menus()

    def _on_quality_scale(self, value: str) -> None:
        try:
            self.quality_var.set(int(round(float(value))))
        except ValueError:
            return

    def _shortcut(self, action) -> str:
        action()
        return "break"

    def _on_generic_state_change(self, *_: object) -> None:
        self._schedule_config_save()

    def _on_output_format_change(self, *_: object) -> None:
        self._update_quality_state()
        self._schedule_config_save()

    def _on_resize_mode_change(self, *_: object) -> None:
        self._update_resize_inputs()
        self._schedule_config_save()

    def _update_file_count(self) -> None:
        self.file_count_var.set(self.tr("file_count", count=len(self.file_items)))

    def _refresh_recent_views(self) -> None:
        self.recent_count_var.set(self.tr("recent_count", count=len(self.recent_files)))
        self.recent_listbox.delete(0, "end")
        if not self.recent_files:
            self.recent_listbox.insert("end", self.tr("recent_empty"))
            self.recent_listbox.configure(state="disabled")
        else:
            self.recent_listbox.configure(state="normal")
            for entry in self.recent_files:
                path = Path(entry)
                label = entry
                if not path.exists():
                    label += self.tr("recent_missing_suffix")
                self.recent_listbox.insert("end", label)
        self._refresh_recent_menu()

    def _set_idle_status(self) -> None:
        self.status_var.set(self.tr("status_idle"))
        self.progress_detail_var.set(self.tr("progress_detail_idle"))
        self.progress_percent_var.set("0%")
        self.progress_var.set(0.0)

    def _update_quality_state(self) -> None:
        output_format = self.output_format_var.get().strip().lower()
        if output_format == "png":
            state = "disabled"
            note = self.tr("quality_note_lossless")
        else:
            state = "normal"
            note = self.tr("quality_note_lossy")

        self.quality_scale.configure(state=state)
        self.quality_spinbox.configure(state=state)
        self.quality_note_var.set(note)

    def _update_resize_inputs(self) -> None:
        mode = self.resize_mode_var.get()
        self.width_entry.configure(state="normal" if mode == RESIZE_MODE_WIDTH else "disabled")
        self.height_entry.configure(state="normal" if mode == RESIZE_MODE_HEIGHT else "disabled")
        self.width_height_width_entry.configure(state="normal" if mode == RESIZE_MODE_WIDTH_HEIGHT else "disabled")
        self.width_height_height_entry.configure(state="normal" if mode == RESIZE_MODE_WIDTH_HEIGHT else "disabled")
        self.keep_aspect_check.configure(state="normal" if mode != RESIZE_MODE_ORIGINAL else "disabled")

    def _log(self, message: str, level: str = "INFO") -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{timestamp}] {message}\n", level)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _show_error(self, message: str) -> None:
        self._log(message, "ERROR")
        messagebox.showerror(self.tr("dialog_error"), message)

    def _save_config_now(self, silent: bool = False) -> None:
        if self._suspend_persistence:
            return

        config = self._collect_config()
        if self.config_manager.save(config):
            self.app_config = config
            self._save_error_reported = False
            if not silent:
                self._log(self.tr("log_saved_config", path=str(self.config_manager.path)), "INFO")
            return

        if not self._save_error_reported:
            self._save_error_reported = True
            self._log(self.tr("log_save_config_failed", error=self.config_manager.last_error or "unknown error"), "ERROR")

    def _schedule_config_save(self) -> None:
        if self._suspend_persistence:
            return
        if self._save_after_id is not None:
            self.after_cancel(self._save_after_id)
        self._save_after_id = self.after(350, self._scheduled_save_callback)

    def _scheduled_save_callback(self) -> None:
        self._save_after_id = None
        self._save_config_now(silent=True)

    def _collect_config(self) -> AppConfig:
        return AppConfig(
            language=self.language_var.get(),
            theme=self.theme_var.get(),
            output_dir=self.output_dir_var.get().strip(),
            output_format=self.output_format_var.get().strip().lower(),
            resize_mode=self.resize_mode_var.get(),
            width=self.width_var.get().strip(),
            height=self.height_var.get().strip(),
            keep_aspect_ratio=self.keep_aspect_var.get(),
            quality=int(self.quality_var.get()),
            prefix=self.prefix_var.get(),
            suffix=self.suffix_var.get(),
            recent_files=list(self.recent_files),
            last_open_dir=self.app_config.last_open_dir,
            window_width=max(self.winfo_width(), 1120),
            window_height=max(self.winfo_height(), 760),
            max_workers=self.app_config.max_workers,
        )

    def _validate_affix(self, value: str, label_key: str) -> None:
        invalid_chars = sorted(set(value) & INVALID_FILENAME_CHARS)
        if invalid_chars:
            raise ValueError(self.tr("error_invalid_affix", label=self.tr(label_key), chars=" ".join(invalid_chars)))

    def _parse_positive_int(self, value: str, required_key: str, integer_key: str, positive_key: str) -> int:
        text = str(value).strip()
        if not text:
            raise ValueError(self.tr(required_key))
        try:
            number = int(text)
        except ValueError as exc:
            raise ValueError(self.tr(integer_key)) from exc
        if number <= 0:
            raise ValueError(self.tr(positive_key))
        return number

    def _parse_quality(self) -> int:
        try:
            quality = int(self.quality_var.get())
        except (TypeError, ValueError) as exc:
            raise ValueError(self.tr("error_quality_integer")) from exc
        if not 1 <= quality <= 100:
            raise ValueError(self.tr("error_quality_range"))
        return quality

    def _build_options_from_ui(self) -> ConversionOptions:
        if not self.file_items:
            raise ValueError(self.tr("error_no_files"))

        output_dir_text = self.output_dir_var.get().strip()
        if not output_dir_text:
            raise ValueError(self.tr("error_output_dir_required"))

        output_dir = Path(output_dir_text)
        if not output_dir.exists() or not output_dir.is_dir():
            raise ValueError(self.tr("error_output_dir_missing"))

        output_format = self.output_format_var.get().strip().lower()
        if output_format not in OUTPUT_FORMAT_MAP:
            raise ValueError(self.tr("error_invalid_output_format"))

        resize_mode = self.resize_mode_var.get()
        width = None
        height = None
        if resize_mode in {RESIZE_MODE_WIDTH, RESIZE_MODE_WIDTH_HEIGHT}:
            width = self._parse_positive_int(self.width_var.get(), "error_width_required", "error_width_integer", "error_width_positive")
        if resize_mode in {RESIZE_MODE_HEIGHT, RESIZE_MODE_WIDTH_HEIGHT}:
            height = self._parse_positive_int(self.height_var.get(), "error_height_required", "error_height_integer", "error_height_positive")

        prefix = self.prefix_var.get()
        suffix = self.suffix_var.get()
        self._validate_affix(prefix, "label_prefix")
        self._validate_affix(suffix, "label_suffix")

        return ConversionOptions(
            output_dir=output_dir,
            output_format=output_format,
            resize_mode=resize_mode,
            width=width,
            height=height,
            keep_aspect_ratio=self.keep_aspect_var.get(),
            quality=self._parse_quality(),
            prefix=prefix,
            suffix=suffix,
        )

    def _resolve_initial_dir(self) -> Optional[str]:
        candidates = [
            self.app_config.last_open_dir,
            self.output_dir_var.get().strip(),
            str(runtime_root()),
        ]
        for candidate in candidates:
            if candidate and Path(candidate).exists():
                return candidate
        return None

    def add_files(self) -> None:
        file_paths = filedialog.askopenfilenames(
            title=self.tr("menu_add_files"),
            initialdir=self._resolve_initial_dir(),
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.webp"),
                ("PNG", "*.png"),
                ("JPEG", "*.jpg *.jpeg"),
                ("WEBP", "*.webp"),
                ("All Files", "*.*"),
            ],
        )
        if not file_paths:
            return
        self._add_input_paths([Path(path) for path in file_paths], source_label="dialog")

    def _expand_input_paths(self, input_paths: list[Path]) -> tuple[list[Path], int]:
        expanded: list[Path] = []
        unsupported_count = 0
        for input_path in input_paths:
            path = input_path.expanduser()
            if not path.exists():
                unsupported_count += 1
                continue
            if path.is_dir():
                image_files = sorted(child for child in path.iterdir() if child.is_file() and is_supported_image_file(child))
                if image_files:
                    expanded.extend(image_files)
                    self._log(self.tr("log_folder_expanded", count=len(image_files), name=path.name), "INFO")
                else:
                    self._log(self.tr("log_no_images_in_folder", name=path.name), "ERROR")
                    unsupported_count += 1
                continue
            expanded.append(path)
        return expanded, unsupported_count

    def _add_input_paths(self, input_paths: list[Path], source_label: str = "input") -> int:
        expanded_paths, unsupported_count = self._expand_input_paths(input_paths)
        added_count = 0
        duplicate_count = 0
        recent_candidates: list[str] = []

        for path in expanded_paths:
            resolved = path.resolve()
            recent_candidates.append(str(resolved))
            if not is_supported_image_file(resolved):
                unsupported_count += 1
                self._log(self.tr("log_skipped_unsupported_file", name=resolved.name), "ERROR")
                continue
            if str(resolved) in self.file_items:
                duplicate_count += 1
                continue
            try:
                item = read_image_metadata(resolved)
            except Exception as exc:
                self._log(self.tr("log_file_read_failed", name=resolved.name, error=exc), "ERROR")
                continue

            self.file_items[str(resolved)] = item
            self.file_tree.insert(
                "",
                "end",
                iid=str(resolved),
                values=(
                    resolved.name,
                    item.format_name,
                    format_bytes(item.file_size),
                    format_dimensions(item.width, item.height),
                    str(resolved),
                ),
            )
            added_count += 1

        if recent_candidates:
            self._push_recent_files(recent_candidates)
            first_parent = Path(recent_candidates[0]).parent
            self.app_config.last_open_dir = str(first_parent)

        self._update_file_count()
        self._refresh_recent_views()
        self._schedule_config_save()

        if added_count:
            self._log(self.tr("log_added_files", count=added_count), "INFO")
        if duplicate_count:
            self._log(self.tr("log_duplicate_files", count=duplicate_count), "INFO")
        if unsupported_count:
            self._log(self.tr("log_unsupported_files", count=unsupported_count), "ERROR")
        if added_count and source_label == "recent":
            self._log(self.tr("log_recent_added", count=added_count), "INFO")

        return added_count

    def _push_recent_files(self, paths: list[str]) -> None:
        merged = dedupe_preserve_order(paths + self.recent_files)
        self.recent_files = merged[:MAX_RECENT_FILES]

    def remove_selected_files(self) -> None:
        selected_ids = self.file_tree.selection()
        if not selected_ids:
            return
        for item_id in selected_ids:
            self.file_tree.delete(item_id)
            self.file_items.pop(item_id, None)
        self._update_file_count()
        self._schedule_config_save()
        self._log(self.tr("log_removed_files", count=len(selected_ids)), "INFO")

    def clear_files(self) -> None:
        if not self.file_items:
            return
        self.file_tree.delete(*self.file_tree.get_children())
        self.file_items.clear()
        self._update_file_count()
        self._schedule_config_save()
        self._log(self.tr("log_clear_files"), "INFO")

    def clear_recent_history(self) -> None:
        self.recent_files.clear()
        self._refresh_recent_views()
        self._schedule_config_save()
        self._log(self.tr("log_clear_recent"), "INFO")

    def clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self._log(self.tr("log_clear_log"), "INFO")

    def choose_output_directory(self) -> None:
        directory = filedialog.askdirectory(title=self.tr("menu_output_dir"), initialdir=self._resolve_initial_dir())
        if not directory:
            return
        self.output_dir_var.set(directory)
        self._log(self.tr("log_output_dir_set", path=directory), "INFO")

    def add_selected_recent_files(self) -> None:
        if not self.recent_files:
            self._log(self.tr("log_select_recent_empty"), "INFO")
            return
        selection = self.recent_listbox.curselection()
        if not selection:
            self._show_error(self.tr("error_recent_selection_required"))
            return
        selected_paths = [Path(self.recent_files[index]) for index in selection if index < len(self.recent_files)]
        self._add_input_paths(selected_paths, source_label="recent")

    def add_recent_file_by_path(self, path_text: str) -> None:
        path = Path(path_text)
        if not path.exists():
            self._log(self.tr("log_missing_recent_file", path=path_text), "ERROR")
            self._refresh_recent_views()
            return
        self._add_input_paths([path], source_label="recent")

    def start_conversion(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            self._show_error(self.tr("error_conversion_in_progress"))
            return

        try:
            options = self._build_options_from_ui()
        except ValueError as exc:
            self._show_error(str(exc))
            return

        file_paths = [Path(path) for path in self.file_items]
        self.worker_count = min(len(file_paths), max(1, self.app_config.max_workers))
        self._set_running_state(True)
        self.progress_var.set(0)
        self.progress_percent_var.set("0%")
        self.progress_detail_var.set(self.tr("progress_detail", done=0, total=len(file_paths)))
        self.status_var.set(self.tr("status_converting", done=0, total=len(file_paths)))
        self._log(self.tr("log_start_conversion", count=len(file_paths), workers=self.worker_count), "INFO")

        self.worker_thread = threading.Thread(
            target=self._run_conversion_worker,
            args=(file_paths, options, self.worker_count),
            daemon=True,
        )
        self.worker_thread.start()
        self.after(100, self._process_result_queue)

    def _run_conversion_worker(self, file_paths: list[Path], options: ConversionOptions, worker_count: int) -> None:
        total = len(file_paths)
        success_count = 0
        error_count = 0

        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            future_map = {executor.submit(convert_single_image, path, options): path for path in file_paths}
            for done_count, future in enumerate(as_completed(future_map), start=1):
                result = future.result()
                if result.success:
                    success_count += 1
                else:
                    error_count += 1
                self.result_queue.put(("result", done_count, total, success_count, error_count, result))

        self.result_queue.put(("done", success_count, error_count, total))

    def _process_result_queue(self) -> None:
        while True:
            try:
                event = self.result_queue.get_nowait()
            except queue.Empty:
                break

            event_type = event[0]
            if event_type == "result":
                _, done_count, total, success_count, error_count, result = event
                progress = (done_count / total) * 100 if total else 0
                self.progress_var.set(progress)
                self.progress_percent_var.set(f"{int(round(progress))}%")
                self.progress_detail_var.set(self.tr("progress_detail", done=done_count, total=total))
                self.status_var.set(self.tr("status_converting", done=done_count, total=total))
                level = "SUCCESS" if result.success else "ERROR"
                self._log(result.message, level)
                if done_count == total:
                    self.status_var.set(self.tr("status_complete", success=success_count, error=error_count))
            elif event_type == "done":
                _, success_count, error_count, total = event
                self.progress_var.set(100 if total else 0)
                self.progress_percent_var.set("100%" if total else "0%")
                self.progress_detail_var.set(self.tr("progress_detail", done=total, total=total) if total else self.tr("progress_detail_idle"))
                self.status_var.set(self.tr("status_complete", success=success_count, error=error_count))
                self._set_running_state(False)
                if error_count:
                    self._log(self.tr("log_conversion_partial"), "ERROR")
                else:
                    self._log(self.tr("log_conversion_complete"), "SUCCESS")
                self._schedule_config_save()
                return

        if self.worker_thread and self.worker_thread.is_alive():
            self.after(100, self._process_result_queue)
        elif not self.result_queue.empty():
            self.after(100, self._process_result_queue)

    def _set_running_state(self, running: bool) -> None:
        base_state = "disabled" if running else "normal"
        for widget in (
            self.add_files_button,
            self.remove_files_button,
            self.clear_files_button,
            self.output_dir_entry,
            self.output_dir_button,
            self.width_entry,
            self.height_entry,
            self.width_height_width_entry,
            self.width_height_height_entry,
            self.quality_scale,
            self.quality_spinbox,
            self.prefix_entry,
            self.suffix_entry,
            self.resize_original_radio,
            self.resize_width_radio,
            self.resize_height_radio,
            self.resize_width_height_radio,
            self.keep_aspect_check,
            self.convert_button,
            self.add_recent_button,
            self.clear_recent_button,
        ):
            widget.configure(state=base_state)

        self.output_format_combo.configure(state="disabled" if running else "readonly")
        self.recent_listbox.configure(state="disabled" if running else ("normal" if self.recent_files else "disabled"))
        self.theme_button.configure(state=base_state)
        self.language_button.configure(state=base_state)
        self.config_button.configure(state=base_state)
        self.shortcuts_button.configure(state=base_state)
        self.clear_log_button.configure(state=base_state)
        if not running:
            self._update_resize_inputs()
            self._update_quality_state()

    def _parse_drop_paths(self, raw_data: str) -> list[Path]:
        try:
            raw_items = self.tk.splitlist(raw_data)
        except tk.TclError as exc:
            raise ValueError(self.tr("error_drop_invalid")) from exc

        paths: list[Path] = []
        for item in raw_items:
            cleaned = item.strip().strip("{}")
            if cleaned:
                paths.append(Path(cleaned))
        return paths

    def _handle_drop(self, event) -> str:
        try:
            paths = self._parse_drop_paths(event.data)
        except ValueError as exc:
            self._show_error(str(exc))
            return "break"

        self._add_input_paths(paths, source_label="drop")
        return "break"

    def toggle_theme(self) -> None:
        new_theme = "light" if self.theme_var.get() == "dark" else "dark"
        self.set_theme(new_theme)

    def set_theme(self, theme: str) -> None:
        if theme not in THEME_PALETTES:
            return
        self.theme_var.set(theme)
        self._apply_theme()
        self._refresh_texts()
        self._log(self.tr("log_theme_switched"), "INFO")
        self._schedule_config_save()

    def toggle_language(self) -> None:
        new_language = "en" if self.language_var.get() == "ja" else "ja"
        self.set_language(new_language)

    def set_language(self, language: str) -> None:
        if language not in TRANSLATIONS:
            return
        self.language_var.set(language)
        self._refresh_texts()
        self._set_idle_status() if not (self.worker_thread and self.worker_thread.is_alive()) and not self.file_items else None
        self._log(self.tr("log_language_switched"), "INFO")
        self._schedule_config_save()

    def show_shortcuts(self) -> None:
        messagebox.showinfo(self.tr("dialog_shortcuts_title"), self.tr("dialog_shortcuts_body"))

    def show_dnd_info(self) -> None:
        key = "dialog_about_dnd_enabled" if DND_AVAILABLE else "dialog_about_dnd_disabled"
        messagebox.showinfo(self.tr("dialog_dnd_title"), self.tr(key))

    def open_config_file(self) -> None:
        path = self.config_manager.path
        if not path.exists():
            self._save_config_now(silent=True)
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                os.system(f'open "{path}"')
            else:
                os.system(f'xdg-open "{path}"')
        except Exception as exc:
            self._log(self.tr("log_open_config_failed", error=exc), "ERROR")

    def on_close(self) -> None:
        self._save_config_now(silent=True)
        self.destroy()


def main() -> None:
    app = ImageConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
