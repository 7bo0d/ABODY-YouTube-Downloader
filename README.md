# ABODY YouTube Downloader

A Python desktop app with a Tkinter interface for downloading YouTube videos or saving audio tracks. Paste a video URL to see the available formats, choose a destination folder, and track download progress.

## Choosing a format

| Option | Saved file | Requires FFmpeg? |
| --- | --- | --- |
| Video + Audio | An MP4 file that already includes audio | No |
| Merge with audio | An MP4 video combined with the highest-bitrate audio track available | Yes |
| Audio | An audio track in its original format, such as M4A or WebM | No |

Available resolutions vary by video. The app lists up to three audio tracks, ordered by bitrate. For **Merge with audio**, the displayed size covers only the video track. The final file also includes audio.

## Getting started on Windows

Install [Python](https://www.python.org/downloads/) with Tcl/Tk and pip. The interface was tested locally with Python 3.12.

1. Select **Code → Download ZIP** on GitHub and extract the archive.
2. Open PowerShell in the folder containing `main.py`.
3. Run these commands to create a virtual environment, install the dependencies, and launch the app.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

To launch the app again, run only the last command from the project folder. If Windows doesn't recognize `py`, use `python -m venv .venv` for the first command.

### Optional setup for merging video and audio

Download [FFmpeg](https://ffmpeg.org/download.html) and add the folder containing `ffmpeg.exe` to your `PATH`. You can also place the executable at `C:\ffmpeg\bin\ffmpeg.exe`.

If you updated `PATH`, open a new PowerShell window and verify the installation before restarting the app.

```powershell
ffmpeg -version
```

## How to use the app

1. Paste the full YouTube video URL and click **CHECK FORMATS**.
2. Confirm the video title, then click **Browse** to choose a destination folder.
3. Select an option under **Available Formats** and click **START DOWNLOAD**.
4. Wait for the confirmation message showing the saved file path. If the filename already exists, the app adds a number, as in `Video (1).mp4`, to preserve the existing file.

Changing the URL clears the previous format list. Click **CHECK FORMATS** again to load the new video's options.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| The app window doesn't open | Run `py -3 -m tkinter`. If no test window opens, use the Python installer to add Tcl/Tk. |
| FFmpeg can't be found | Check the executable path or select **Video + Audio** if available. |
| Formats won't load | Check your connection, verify the URL, and confirm that you can watch the video. If the issue persists, try updating pytubefix with the command below. |
| The file can't be saved | Choose a writable folder with a short path and enough free space for both temporary files and the final download. |

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pytubefix
```

## Testing

Local tests covered the Tkinter interface, clearing formats when the URL changes, preserving existing files, merging locally generated video and audio tracks with FFmpeg, and cleaning up temporary files after a failed merge. Direct downloads from YouTube were not tested in this review.

Only download content you have permission to save.

**Developed by ABDALLAH ALOBAIDY**
