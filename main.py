import os
import re
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from queue import Empty, SimpleQueue
from tempfile import TemporaryDirectory
from tkinter import ttk, filedialog, messagebox
from urllib.parse import urlsplit

from pytubefix import YouTube


events = SimpleQueue()
save_folder = ""
formats = []
busy = False
phase = (0, 99)


def valid_url(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme in ("http", "https")
                and parts.hostname in {"youtube.com", "www.youtube.com",
                                       "m.youtube.com", "music.youtube.com", "youtu.be"}
                and not parts.username and parts.path not in ("", "/"))
    except ValueError:
        return False


def safe_filename(title):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', title).strip()[:100].rstrip(" .")
    if re.fullmatch(r'CON|PRN|AUX|NUL|COM\d|LPT\d', name.split(".")[0], re.I):
        name = "_" + name
    return name or "YouTube_Video"


def get_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe or os.name != "nt":
        return exe
    paths = [Path(r"C:\ffmpeg\bin\ffmpeg.exe")]
    if os.getenv("APPDATA"):
        paths.append(Path(os.environ["APPDATA"]) / "misterdownloadmanager/tools/ffmpeg/9.1.20261207/ffmpeg.exe")
    for key in ("ProgramFiles", "ProgramFiles(x86)"):
        if os.getenv(key):
            paths.append(Path(os.environ[key]) / "ffmpeg/bin/ffmpeg.exe")
    if os.getenv("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WinGet"
        paths.append(base / "Links/ffmpeg.exe")
        paths.extend((base / "Packages").glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe"))
    return next((str(p) for p in paths if p.is_file()), None)


def number(value):
    match = re.search(r"\d+", str(value))
    return int(match[0]) if match else 0


def size_label(stream):
    try:
        mb = stream.filesize_mb
        if mb:
            return f"{mb:.1f} MB" if mb < 1024 else f"{mb / 1024:.2f} GB"
    except Exception:
        pass
    return "Size unknown"


def load_formats(url):
    video = YouTube(url, on_progress_callback=progress_callback)
    streams = video.streams
    audio = sorted(streams.filter(only_audio=True),
                   key=lambda s: number(s.abr), reverse=True)
    choices = []
    for merge in (False, True):
        if merge and not audio:
            continue
        query = dict(adaptive=True, only_video=True) if merge else dict(progressive=True)
        best = {}
        for stream in streams.filter(file_extension="mp4", **query):
            height = number(stream.resolution)
            if height and (height not in best or
                           (stream.bitrate or 0) > (best[height].bitrate or 0)):
                best[height] = stream
        for height, stream in sorted(best.items()):
            mode = "Merge with audio (FFmpeg) | Video size" if merge else "Video + Audio"
            label = f"🎬 {height}p | MP4 | {mode} | {size_label(stream)}"
            choices.append((label, stream, audio[0] if merge else None))
    for stream in audio[:3]:
        label = f"🎵 Audio | {stream.abr or 'Unknown'} | {stream.mime_type} | {size_label(stream)}"
        choices.append((label, stream, None))
    return video.title, choices


def progress_callback(stream, chunk, bytes_remaining):
    try:
        total = stream.filesize
    except Exception:
        return
    if total and bytes_remaining is not None:
        start, end = phase
        fraction = max(0, min(1, 1 - bytes_remaining / total))
        events.put((progress, (start + fraction * (end - start),)))


def publish(source, folder, title):
    # Reserve the name exclusively even if another download finishes at once.
    index = 0
    while True:
        suffix = f" ({index})" if index else ""
        target = folder / (safe_filename(title) + suffix + source.suffix)
        try:
            target.touch(exist_ok=False)
        except FileExistsError:
            index += 1
            continue
        try:
            source.replace(target)
        except OSError:
            target.unlink(missing_ok=True)
            raise
        return target


def download_selected(folder, title, stream, audio):
    global phase
    if audio:
        ffmpeg = get_ffmpeg()
        if not ffmpeg:
            raise RuntimeError("Install FFmpeg or choose Video + Audio.")
    with TemporaryDirectory(dir=folder, prefix=".abody-") as tmp:
        def fetch(track, prefix):
            extension = {"video/mp4": ".mp4", "audio/mp4": ".m4a",
                         "audio/webm": ".webm"}.get(track.mime_type)
            if not extension:
                extension = Path(track.default_filename).suffix
            path = track.download(output_path=tmp, filename=prefix + extension, timeout=30)
            if not path or not Path(path).is_file() or not Path(path).stat().st_size:
                raise RuntimeError("Download did not produce a file.")
            return Path(path)

        phase = (0, 80 if audio else 99)
        result = fetch(stream, "media_")
        if audio:
            phase = (80, 95)
            events.put((status, ("Downloading audio...",)))
            sound = fetch(audio, "audio_")
            events.put((status, ("Merging video and audio...",)))
            merged = Path(tmp) / "merged.mp4"
            proc = subprocess.run(
                [ffmpeg, "-nostdin", "-loglevel", "error", "-i", str(result),
                 "-i", str(sound), "-map", "0:v:0", "-map", "1:a:0",
                 "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", str(merged)],
                capture_output=True, encoding="utf-8", errors="replace")
            if proc.returncode or not merged.is_file() or not merged.stat().st_size:
                raise RuntimeError("FFmpeg merge failed.\n" + proc.stderr[-1000:])
            result = merged
        return publish(result, folder, title)


# Only the Tk event loop touches widgets.
def poll():
    for _ in range(100):
        try:
            callback, args = events.get_nowait()
        except Empty:
            break
        callback(*args)
    root.after(50, poll)


def status(text, color="#3498db"):
    status_label.config(text=text, fg=color)


def progress(value):
    progress_bar.config(value=value)
    progress_label.config(text=f"{value:.0f}%")


def set_busy(value):
    global busy
    busy = value
    for widget in (check_button, browse_button, url_entry):
        widget.config(state="disabled" if busy else "normal")
    format_combo.config(state="disabled" if busy else "readonly")
    download_button.config(state="normal" if formats and not busy else "disabled")


def finish(done, result, error):
    set_busy(False)
    if error is not None:
        status("Operation failed.", "#e74c3c")
        messagebox.showerror("Error", error)
    else:
        done(result)


def run(task, done, *args):
    def worker():
        try:
            result = task(*args)
        except Exception as exc:
            events.put((finish, (done, None, str(exc) or type(exc).__name__)))
        else:
            events.put((finish, (done, result, None)))

    set_busy(True)
    progress(0)
    threading.Thread(target=worker, daemon=True).start()


def select_folder():
    global save_folder
    folder = filedialog.askdirectory(title="Select Download Folder")
    if folder:
        save_folder = folder
        save_path_var.set(folder)
        folder_status.config(text="✓ Folder selected", fg="#27ae60")


def reset_formats(*_):
    formats.clear()
    format_combo.set("")
    format_combo.config(values=[])
    download_button.config(state="disabled")
    progress(0)
    status("Enter a YouTube URL and check formats.")


def show_formats(result):
    global video_title
    video_title, choices = result
    formats.extend(choices)
    format_combo.config(values=[item[0] for item in choices])
    if choices:
        format_combo.current(0)
        download_button.config(state="normal")
        status(f"✓ {len(choices)} formats | {video_title[:60]}", "#27ae60")
    else:
        status("No downloadable formats found.", "#e74c3c")


def check_video():
    if busy:
        return
    reset_formats()
    url = url_entry.get().strip()
    if not valid_url(url):
        messagebox.showerror("Error", "Enter a full YouTube video URL including https://")
        return
    status("Checking formats...")
    run(load_formats, show_formats, url)


def show_success(path):
    progress(100)
    status("✓ Download complete!", "#27ae60")
    messagebox.showinfo("Download complete", f"Saved to:\n{path}")


def start_download():
    if busy:
        return
    if not save_folder or not Path(save_folder).is_dir():
        messagebox.showerror("Error", "Please select a valid save folder.")
        return
    index = format_combo.current()
    if not 0 <= index < len(formats):
        messagebox.showerror("Error", "Check formats and select one first.")
        return
    _, stream, audio = formats[index]
    status("Downloading...")
    run(download_selected, show_success, Path(save_folder), video_title, stream, audio)


if __name__ == "__main__":
    root = tk.Tk()
    root.title(
        "ABODY YouTube Downloader"
    )
    root.geometry(
        "900x650"
    )
    root.resizable(
        True,
        True
    )
    root.configure(
        bg="#f5f7fa"
    )

    # CENTER WINDOW
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    x = (
        screen_width - 900
    ) // 2
    y = (
        screen_height - 650
    ) // 2
    root.geometry(
        f"900x650+{x}+{y}"
    )

    # STYLE
    style = ttk.Style()
    style.theme_use(
        "clam"
    )
    style.configure(
        "TCombobox",
        font=(
            "Segoe UI",
            10
        )
    )
    style.configure(
        "Horizontal.TProgressbar",
        thickness=18
    )

    # HEADER
    header = tk.Frame(
        root,
        bg="#2c3e50",
        height=80
    )
    header.pack(
        fill="x"
    )
    title_label = tk.Label(
        header,
        text="🎬 ABODY YouTube Downloader",
        font=(
            "Segoe UI",
            21,
            "bold"
        ),
        fg="white",
        bg="#2c3e50"
    )
    title_label.pack(
        pady=20
    )

    # MAIN FRAME
    main = tk.Frame(
        root,
        bg="#f5f7fa"
    )
    main.pack(
        fill="both",
        expand=True,
        padx=40,
        pady=25
    )

    # URL LABEL
    tk.Label(
        main,
        text="🔗 YouTube Video URL",
        font=(
            "Segoe UI",
            11,
            "bold"
        ),
        bg="#f5f7fa",
        fg="#2c3e50"
    ).grid(
        row=0,
        column=0,
        sticky="w",
        pady=(0, 6)
    )

    # URL ENTRY
    url_entry = tk.Entry(
        main,
        font=(
            "Segoe UI",
            11
        ),
        relief="flat",
        highlightthickness=1,
        highlightcolor="#3498db"
    )
    url_entry.grid(
        row=1,
        column=0,
        columnspan=2,
        sticky="ew",
        ipady=9,
        padx=(0, 10)
    )

    # CHECK BUTTON
    check_button = tk.Button(
        main,
        text="🔍 CHECK FORMATS",
        command=check_video,
        font=(
            "Segoe UI",
            10,
            "bold"
        ),
        bg="#3498db",
        fg="white",
        activebackground="#2980b9",
        relief="flat",
        padx=20,
        pady=9,
        cursor="hand2"
    )
    check_button.grid(
        row=1,
        column=2
    )

    # SAVE LOCATION LABEL
    tk.Label(
        main,
        text="💾 Save Location",
        font=(
            "Segoe UI",
            11,
            "bold"
        ),
        bg="#f5f7fa",
        fg="#2c3e50"
    ).grid(
        row=2,
        column=0,
        sticky="w",
        pady=(20, 6)
    )

    # SAVE PATH
    save_path_var = tk.StringVar()
    save_entry = tk.Entry(
        main,
        textvariable=save_path_var,
        state="readonly",
        font=(
            "Segoe UI",
            10
        ),
        relief="flat"
    )
    save_entry.grid(
        row=3,
        column=0,
        columnspan=2,
        sticky="ew",
        ipady=7,
        padx=(0, 10)
    )

    # BROWSE BUTTON
    browse_button = tk.Button(
        main,
        text="📁 Browse",
        command=select_folder,
        font=(
            "Segoe UI",
            10,
            "bold"
        ),
        bg="#3498db",
        fg="white",
        activebackground="#2980b9",
        relief="flat",
        padx=18,
        pady=7,
        cursor="hand2"
    )
    browse_button.grid(
        row=3,
        column=2
    )

    # FOLDER STATUS
    folder_status = tk.Label(
        main,
        text="No folder selected",
        font=(
            "Segoe UI",
            9
        ),
        bg="#f5f7fa",
        fg="#e74c3c"
    )
    folder_status.grid(
        row=4,
        column=0,
        columnspan=3,
        sticky="w",
        pady=(5, 15)
    )

    # FORMATS LABEL
    tk.Label(
        main,
        text="🎞️ Available Formats",
        font=(
            "Segoe UI",
            11,
            "bold"
        ),
        bg="#f5f7fa",
        fg="#2c3e50"
    ).grid(
        row=5,
        column=0,
        sticky="w",
        pady=(5, 6)
    )

    # FORMAT COMBOBOX
    format_combo = ttk.Combobox(
        main,
        state="readonly",
        font=(
            "Segoe UI",
            10
        ),
        width=80
    )
    format_combo.grid(
        row=6,
        column=0,
        columnspan=3,
        sticky="ew",
        ipady=6,
        pady=(0, 20)
    )

    # PROGRESS BAR
    progress_bar = ttk.Progressbar(
        main,
        orient="horizontal",
        mode="determinate",
        style="Horizontal.TProgressbar"
    )
    progress_bar.grid(
        row=7,
        column=0,
        columnspan=2,
        sticky="ew",
        pady=(0, 8)
    )

    # PROGRESS LABEL
    progress_label = tk.Label(
        main,
        text="0%",
        font=(
            "Segoe UI",
            9,
            "bold"
        ),
        bg="#f5f7fa",
        fg="#3498db"
    )
    progress_label.grid(
        row=7,
        column=2
    )

    # STATUS LABEL
    status_label = tk.Label(
        main,
        text="✨ Enter a YouTube URL",
        font=(
            "Segoe UI",
            10
        ),
        bg="#f5f7fa",
        fg="#7f8c8d"
    )
    status_label.grid(
        row=8,
        column=0,
        columnspan=3,
        pady=15
    )

    # DOWNLOAD BUTTON
    download_button = tk.Button(
        main,
        text="⬇️ START DOWNLOAD",
        command=start_download,
        font=(
            "Segoe UI",
            12,
            "bold"
        ),
        bg="#2ecc71",
        fg="white",
        activebackground="#27ae60",
        relief="flat",
        padx=35,
        pady=13,
        cursor="hand2",
        state="disabled"
    )
    download_button.grid(
        row=9,
        column=0,
        columnspan=3,
        pady=10
    )

    # GRID CONFIGURATION
    main.columnconfigure(
        0,
        weight=1
    )
    main.columnconfigure(
        1,
        weight=1
    )

    # FOOTER
    tk.Label(
        root,
        text="Designed by ABDALLAH ALOBAIDY",
        font=(
            "Segoe UI",
            8
        ),
        bg="#f5f7fa",
        fg="#bdc3c7"
    ).pack(
        side="bottom",
        pady=10
    )

    # START APPLICATION
    url_var = tk.StringVar()
    url_entry.configure(textvariable=url_var)
    url_var.trace_add("write", reset_formats)
    poll()
    root.mainloop()
