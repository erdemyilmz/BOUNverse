# Place source videos here

The pipeline never downloads from YouTube. Put copies you obtained with the creators'
permission (original files from the creators are best: highest bitrate, no re-encoding)
in this folder. A file is matched when its name contains the video id:

| Video id      | Source                                        | Example file name        |
|---------------|-----------------------------------------------|--------------------------|
| TMsyf4WBJ9Q   | https://www.youtube.com/watch?v=TMsyf4WBJ9Q   | TMsyf4WBJ9Q.mp4          |
| HWS0S5J4CrM   | https://www.youtube.com/watch?v=HWS0S5J4CrM   | HWS0S5J4CrM.mp4          |
| VVJPXdi_8Rc   | https://www.youtube.com/watch?v=VVJPXdi_8Rc   | VVJPXdi_8Rc.mp4          |
| kmAyQmmXuNQ   | https://www.youtube.com/watch?v=kmAyQmmXuNQ   | kmAyQmmXuNQ.mov          |

Accepted extensions: .mp4 .mkv .webm .mov .avi .m4v. Other video files placed here are
processed too (id = file name without extension). Then run, from `pipeline/`:

    .venv\Scripts\python.exe main.py video

Video files and extracted frames are git-ignored (data/.gitignore).
