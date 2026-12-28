import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pytubefix import YouTube
import threading
import subprocess
import shutil
import os
import re


# =========================================================
# GLOBAL VARIABLES
# =========================================================

save_folder = ""
youtube = None
streams_list = []
download_running = False


# =========================================================
# UI SAFE UPDATE
# =========================================================

def ui_call(function, *args, **kwargs):
    root.after(
        0,
        lambda: function(*args, **kwargs)
    )


# =========================================================
# SAFE FILE NAME
# =========================================================

def safe_filename(filename):

    filename = re.sub(
        r'[<>:"/\\|?*]',
        '',
        filename
    )

    filename = filename.strip()

    if not filename:
        filename = "YouTube_Video"

    return filename


# =========================================================
# FILE SIZE
# =========================================================

def format_size(size_mb):

    if size_mb is None:
        return "Unknown"

    try:

        if size_mb < 1024:
            return f"{size_mb:.1f} MB"

        return f"{size_mb / 1024:.2f} GB"

    except Exception:

        return "Unknown"


# =========================================================
# SELECT FOLDER
# =========================================================

def select_folder():

    global save_folder

    folder = filedialog.askdirectory(
        title="Select Download Folder"
    )

    if folder:

        save_folder = folder

        save_path_var.set(folder)

        folder_status.config(
            text="✓ Folder selected",
            fg="#27ae60"
        )

    else:

        folder_status.config(
            text="No folder selected",
            fg="#e74c3c"
        )


# =========================================================
# CHECK FFMPEG
# =========================================================

def get_ffmpeg():

    # First try PATH
    ffmpeg = shutil.which("ffmpeg")

    if ffmpeg:
        return ffmpeg

    # Common Windows locations
    possible_paths = [

        r"C:\ffmpeg\bin\ffmpeg.exe",

        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",

        r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",

        os.path.expandvars(
            r"%LOCALAPPDATA%\Microsoft\WinGet\Packages"
        )

    ]

    for path in possible_paths:

        if os.path.isfile(path):
            return path

    return None


# =========================================================
# CHECK VIDEO
# =========================================================

def check_video():

    global download_running

    if download_running:
        return

    url = url_entry.get().strip()

    if not url:

        messagebox.showerror(
            "Error",
            "Please enter YouTube URL."
        )

        return

    if (
        "youtube.com" not in url
        and
        "youtu.be" not in url
    ):

        messagebox.showerror(
            "Error",
            "Invalid YouTube URL."
        )

        return

    check_button.config(
        state="disabled"
    )

    download_button.config(
        state="disabled"
    )

    format_combo.set("")

    format_combo["values"] = []

    streams_list.clear()

    progress_bar["value"] = 0

    progress_label.config(
        text="0%"
    )

    status_label.config(
        text="⏳ Connecting to YouTube...",
        fg="#3498db"
    )

    thread = threading.Thread(
        target=load_formats,
        args=(url,),
        daemon=True
    )

    thread.start()


# =========================================================
# LOAD FORMATS
# =========================================================

def load_formats(url):

    global youtube
    global streams_list

    try:

        print()
        print("=" * 60)
        print("CONNECTING TO YOUTUBE")
        print("=" * 60)

        # IMPORTANT:
        # Progress callback belongs here,
        # NOT inside stream.download()

        youtube = YouTube(
            url,
            on_progress_callback=progress_callback
        )

        print()
        print("TITLE:")
        print(youtube.title)

        streams_list.clear()

        # =================================================
        # PROGRESSIVE STREAMS
        # Video + Audio
        # =================================================

        progressive = youtube.streams.filter(
            progressive=True,
            file_extension="mp4"
        )

        progressive = list(progressive)

        # Keep best stream for each resolution
        progressive_dict = {}

        for stream in progressive:

            if not stream.resolution:
                continue

            try:

                resolution = int(
                    stream.resolution.replace(
                        "p",
                        ""
                    )
                )

            except Exception:

                continue

            if resolution not in progressive_dict:

                progressive_dict[
                    resolution
                ] = stream

            else:

                old_stream = progressive_dict[
                    resolution
                ]

                old_size = (
                    old_stream.filesize_mb
                    or 0
                )

                new_size = (
                    stream.filesize_mb
                    or 0
                )

                if new_size > old_size:

                    progressive_dict[
                        resolution
                    ] = stream

        progressive = list(
            progressive_dict.values()
        )

        progressive.sort(
            key=lambda stream: int(
                stream.resolution.replace(
                    "p",
                    ""
                )
            )
        )

        # =================================================
        # ADAPTIVE VIDEO
        # Video Only
        # =================================================

        adaptive_video = youtube.streams.filter(
            adaptive=True,
            only_video=True,
            file_extension="mp4"
        )

        adaptive_video = list(
            adaptive_video
        )

        video_dict = {}

        for stream in adaptive_video:

            if not stream.resolution:
                continue

            try:

                resolution = int(
                    stream.resolution.replace(
                        "p",
                        ""
                    )
                )

            except Exception:

                continue

            if resolution not in video_dict:

                video_dict[
                    resolution
                ] = stream

            else:

                old_stream = video_dict[
                    resolution
                ]

                old_bitrate = (
                    old_stream.bitrate
                    or 0
                )

                new_bitrate = (
                    stream.bitrate
                    or 0
                )

                if new_bitrate > old_bitrate:

                    video_dict[
                        resolution
                    ] = stream

        adaptive_video = list(
            video_dict.values()
        )

        adaptive_video.sort(
            key=lambda stream: int(
                stream.resolution.replace(
                    "p",
                    ""
                )
            )
        )

        # =================================================
        # AUDIO
        # =================================================

        audio_streams = youtube.streams.filter(
            only_audio=True
        )

        audio_streams = list(
            audio_streams
        )

        audio_streams.sort(
            key=lambda stream: int(
                stream.abr.replace(
                    "kbps",
                    ""
                )
            )
            if stream.abr
            else 0,
            reverse=True
        )

        # =================================================
        # ADD PROGRESSIVE
        # =================================================

        for stream in progressive:

            size = format_size(
                stream.filesize_mb
            )

            label = (
                f"🎬 {stream.resolution} | "
                f"MP4 | "
                f"Video + Audio | "
                f"{size}"
            )

            streams_list.append(
                {
                    "stream": stream,
                    "type": "progressive",
                    "label": label
                }
            )

        # =================================================
        # ADD ADAPTIVE VIDEO
        # =================================================

        for stream in adaptive_video:

            size = format_size(
                stream.filesize_mb
            )

            label = (
                f"🎬 {stream.resolution} | "
                f"MP4 | "
                f"Video Only + Audio Merge | "
                f"{size}"
            )

            streams_list.append(
                {
                    "stream": stream,
                    "type": "adaptive",
                    "label": label
                }
            )

        # =================================================
        # ADD AUDIO
        # =================================================

        for stream in audio_streams[:3]:

            abr = (
                stream.abr
                if stream.abr
                else "Unknown"
            )

            size = format_size(
                stream.filesize_mb
            )

            label = (
                f"🎵 Audio | "
                f"{abr} | "
                f"{stream.mime_type} | "
                f"{size}"
            )

            streams_list.append(
                {
                    "stream": stream,
                    "type": "audio",
                    "label": label
                }
            )

        # =================================================
        # PRINT FORMATS
        # =================================================

        print()
        print("=" * 60)
        print("AVAILABLE FORMATS")
        print("=" * 60)

        for index, item in enumerate(
            streams_list
        ):

            print(
                index,
                "-",
                item["label"]
            )

        # =================================================
        # UPDATE COMBOBOX
        # =================================================

        formats = [
            item["label"]
            for item in streams_list
        ]

        ui_call(
            format_combo.config,
            values=formats
        )

        if formats:

            ui_call(
                format_combo.current,
                0
            )

            ui_call(
                download_button.config,
                state="normal"
            )

            ui_call(
                status_label.config,
                text=(
                    f"✓ Found {len(formats)} available formats"
                ),
                fg="#27ae60"
            )

        else:

            ui_call(
                status_label.config,
                text="❌ No downloadable formats found.",
                fg="#e74c3c"
            )

    except Exception as error:

        print()
        print("=" * 60)
        print("FORMAT ERROR")
        print("=" * 60)
        print(error)

        error_text = str(error)

        ui_call(
            status_label.config,
            text=f"❌ {error_text[:120]}",
            fg="#e74c3c"
        )

        ui_call(
            messagebox.showerror,
            "YouTube Error",
            error_text
        )

    finally:

        ui_call(
            check_button.config,
            state="normal"
        )


# =========================================================
# PROGRESS
# =========================================================

def progress_callback(
    stream,
    chunk,
    bytes_remaining
):

    try:

        total_size = stream.filesize

        if not total_size:
            return

        bytes_downloaded = (
            total_size
            -
            bytes_remaining
        )

        percentage = (
            bytes_downloaded
            /
            total_size
        ) * 100

        ui_call(
            progress_bar.config,
            value=percentage
        )

        ui_call(
            progress_label.config,
            text=f"{percentage:.1f}%"
        )

    except Exception:
        pass


# =========================================================
# START DOWNLOAD
# =========================================================

def start_download():

    global download_running

    print()
    print("=" * 60)
    print("DOWNLOAD BUTTON PRESSED")
    print("=" * 60)

    if download_running:
        return

    if not save_folder:

        messagebox.showerror(
            "Error",
            "Please select a save folder first."
        )

        return

    if not streams_list:

        messagebox.showerror(
            "Error",
            "Please check the video formats first."
        )

        return

    index = format_combo.current()

    if index < 0:

        messagebox.showerror(
            "Error",
            "Please select a format."
        )

        return

    selected = streams_list[index]

    stream = selected["stream"]

    stream_type = selected["type"]

    print(
        "Selected:",
        selected["label"]
    )

    download_running = True

    check_button.config(
        state="disabled"
    )

    download_button.config(
        state="disabled"
    )

    progress_bar["value"] = 0

    progress_label.config(
        text="0%"
    )

    status_label.config(
        text="⏳ Starting download...",
        fg="#3498db"
    )

    thread = threading.Thread(
        target=download_selected,
        args=(
            stream,
            stream_type
        ),
        daemon=True
    )

    thread.start()


# =========================================================
# DOWNLOAD SELECTED
# =========================================================

def download_selected(
    stream,
    stream_type
):

    global download_running

    try:

        # =================================================
        # AUDIO ONLY
        # =================================================

        if stream_type == "audio":

            ui_call(
                status_label.config,
                text="🎵 Downloading audio...",
                fg="#3498db"
            )

            # IMPORTANT:
            # No on_progress_callback here
            audio_path = stream.download(
                output_path=save_folder
            )

            ui_call(
                progress_bar.config,
                value=100
            )

            ui_call(
                progress_label.config,
                text="100%"
            )

            show_success(
                audio_path
            )

            return

        # =================================================
        # PROGRESSIVE
        # =================================================

        if stream_type == "progressive":

            ui_call(
                status_label.config,
                text="📥 Downloading video + audio...",
                fg="#3498db"
            )

            # IMPORTANT:
            # No on_progress_callback here
            file_path = stream.download(
                output_path=save_folder
            )

            ui_call(
                progress_bar.config,
                value=100
            )

            ui_call(
                progress_label.config,
                text="100%"
            )

            show_success(
                file_path
            )

            return

        # =================================================
        # ADAPTIVE
        # =================================================

        if stream_type == "adaptive":

            ffmpeg = get_ffmpeg()

            if not ffmpeg:

                error_message = (
                    "FFmpeg was not found.\n\n"
                    "This quality is Video Only "
                    "and needs FFmpeg to merge "
                    "video and audio.\n\n"
                    "Please install FFmpeg and make "
                    "sure this command works:\n\n"
                    "ffmpeg -version"
                )

                ui_call(
                    messagebox.showerror,
                    "FFmpeg Required",
                    error_message
                )

                ui_call(
                    status_label.config,
                    text="❌ FFmpeg not found.",
                    fg="#e74c3c"
                )

                return

            # =================================================
            # DOWNLOAD VIDEO
            # =================================================

            ui_call(
                status_label.config,
                text="📥 Downloading video...",
                fg="#3498db"
            )

            video_path = stream.download(
                output_path=save_folder,
                filename_prefix="TEMP_VIDEO_"
            )

            print(
                "Video downloaded:",
                video_path
            )

            # =================================================
            # FIND BEST AUDIO
            # =================================================

            ui_call(
                status_label.config,
                text="🔎 Finding best audio...",
                fg="#3498db"
            )

            audio_streams = youtube.streams.filter(
                only_audio=True
            )

            audio_streams = list(
                audio_streams
            )

            audio_streams.sort(
                key=lambda s: int(
                    s.abr.replace(
                        "kbps",
                        ""
                    )
                )
                if s.abr
                else 0,
                reverse=True
            )

            if not audio_streams:

                raise Exception(
                    "No audio stream was found."
                )

            audio_stream = audio_streams[0]

            print(
                "Audio:",
                audio_stream
            )

            # =================================================
            # DOWNLOAD AUDIO
            # =================================================

            ui_call(
                status_label.config,
                text="🎵 Downloading audio...",
                fg="#3498db"
            )

            audio_path = audio_stream.download(
                output_path=save_folder,
                filename_prefix="TEMP_AUDIO_"
            )

            print(
                "Audio downloaded:",
                audio_path
            )

            # =================================================
            # FINAL FILE NAME
            # =================================================

            title = safe_filename(
                youtube.title
            )

            final_path = os.path.join(
                save_folder,
                title + ".mp4"
            )

            counter = 1

            while os.path.exists(
                final_path
            ):

                final_path = os.path.join(
                    save_folder,
                    f"{title} ({counter}).mp4"
                )

                counter += 1

            # =================================================
            # MERGE
            # =================================================

            ui_call(
                status_label.config,
                text="🔄 Merging video + audio...",
                fg="#3498db"
            )

            command = [

                ffmpeg,

                "-y",

                "-i",
                video_path,

                "-i",
                audio_path,

                "-map",
                "0:v:0",

                "-map",
                "1:a:0",

                "-c:v",
                "copy",

                "-c:a",
                "aac",

                "-movflags",
                "+faststart",

                final_path
            ]

            print()
            print("FFMPEG COMMAND:")
            print(
                " ".join(
                    command
                )
            )

            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            if result.returncode != 0:

                print(
                    result.stderr
                )

                raise Exception(
                    "FFmpeg merge failed:\n\n"
                    +
                    result.stderr[-1500:]
                )

            # =================================================
            # DELETE TEMP FILES
            # =================================================

            try:

                if os.path.exists(
                    video_path
                ):

                    os.remove(
                        video_path
                    )

            except Exception as error:

                print(
                    "Could not delete video temp:",
                    error
                )

            try:

                if os.path.exists(
                    audio_path
                ):

                    os.remove(
                        audio_path
                    )

            except Exception as error:

                print(
                    "Could not delete audio temp:",
                    error
                )

            # =================================================
            # SUCCESS
            # =================================================

            ui_call(
                progress_bar.config,
                value=100
            )

            ui_call(
                progress_label.config,
                text="100%"
            )

            show_success(
                final_path
            )

    except Exception as error:

        print()
        print("=" * 60)
        print("DOWNLOAD ERROR")
        print("=" * 60)
        print(error)

        error_text = str(error)

        ui_call(
            status_label.config,
            text=f"❌ {error_text[:150]}",
            fg="#e74c3c"
        )

        ui_call(
            messagebox.showerror,
            "Download Error",
            error_text
        )

    finally:

        download_running = False

        ui_call(
            check_button.config,
            state="normal"
        )

        ui_call(
            download_button.config,
            state=(
                "normal"
                if streams_list
                else "disabled"
            )
        )


# =========================================================
# SUCCESS MESSAGE
# =========================================================

def show_success(
    file_path
):

    ui_call(
        status_label.config,
        text="✅ Download completed successfully!",
        fg="#27ae60"
    )

    ui_call(
        messagebox.showinfo,
        "Download Complete",
        "Video downloaded successfully!\n\n"
        f"Saved to:\n{file_path}"
    )


# =========================================================
# MAIN WINDOW
# =========================================================

root = tk.Tk()

root.title(
    "ABODY YouTube Downloader"
)

root.geometry(
    "900x650"
)

root.resizable(
    False,
    False
)

root.configure(
    bg="#f5f7fa"
)


# =========================================================
# CENTER WINDOW
# =========================================================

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


# =========================================================
# STYLE
# =========================================================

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


# =========================================================
# HEADER
# =========================================================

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


# =========================================================
# MAIN FRAME
# =========================================================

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


# =========================================================
# URL LABEL
# =========================================================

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


# =========================================================
# URL ENTRY
# =========================================================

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


# =========================================================
# CHECK BUTTON
# =========================================================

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


# =========================================================
# SAVE LOCATION LABEL
# =========================================================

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


# =========================================================
# SAVE PATH
# =========================================================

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


# =========================================================
# BROWSE BUTTON
# =========================================================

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


# =========================================================
# FOLDER STATUS
# =========================================================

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


# =========================================================
# FORMATS LABEL
# =========================================================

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


# =========================================================
# FORMAT COMBOBOX
# =========================================================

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


# =========================================================
# PROGRESS BAR
# =========================================================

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


# =========================================================
# PROGRESS LABEL
# =========================================================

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


# =========================================================
# STATUS LABEL
# =========================================================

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


# =========================================================
# DOWNLOAD BUTTON
# =========================================================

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


# =========================================================
# GRID CONFIGURATION
# =========================================================

main.columnconfigure(
    0,
    weight=1
)

main.columnconfigure(
    1,
    weight=1
)


# =========================================================
# FOOTER
# =========================================================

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


# =========================================================
# START APPLICATION
# =========================================================


root.mainloop()