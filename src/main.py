import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import yt_dlp
import os
import threading
import queue
import sys
import subprocess
import re

class YouTubeDownloaderApp:
    """
    YouTube動画をダウンロードするためのTkinter GUIアプリケーション (yt-dlp版)。
    """
    def __init__(self, root):
        self.root = root
        self.root.title("YouTubeダウンローダー (yt-dlp版)")
        self.root.geometry("550x320")
        self.root.resizable(False, False)

        self.style = ttk.Style(self.root)
        self.style.theme_use('clam')

        self.is_processing = False
        self.ui_queue = queue.Queue()

        self.create_widgets()
        self.root.after(100, self.process_queue)

    def create_widgets(self):
        """UIウィジェットを作成し、ウィンドウに配置します。"""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- URL入力 ---
        url_frame = ttk.LabelFrame(main_frame, text="YouTube URL")
        url_frame.pack(fill=tk.X, padx=5, pady=5)
        self.url = tk.StringVar()
        url_entry = ttk.Entry(url_frame, textvariable=self.url, width=60)
        url_entry.pack(fill=tk.X, padx=5, pady=5, expand=True)
        url_entry.bind('<FocusIn>', lambda e: e.widget.select_range(0, tk.END))

        # --- 出力先 ---
        output_frame = ttk.LabelFrame(main_frame, text="出力先フォルダ")
        output_frame.pack(fill=tk.X, padx=5, pady=5)
        self.output_path = tk.StringVar(value=os.path.join(os.path.expanduser('~'), 'Downloads'))
        output_entry = ttk.Entry(output_frame, textvariable=self.output_path, width=50)
        output_entry.pack(side=tk.LEFT, fill=tk.X, padx=5, pady=5, expand=True)
        output_button = ttk.Button(output_frame, text="選択...", command=self.choose_output_folder)
        output_button.pack(side=tk.RIGHT, padx=5, pady=5)

        # --- ダウンロード形式 ---
        format_frame = ttk.LabelFrame(main_frame, text="ダウンロード形式")
        format_frame.pack(fill=tk.X, padx=5, pady=5)
        self.download_type = tk.StringVar(value="video_mp4")
        
        formats = [
            ("動画 (MP4)", "video_mp4"),
            ("音声 (MP3)", "audio_mp3"),
            ("音声 (WAV)", "audio_wav"),
            ("音声 (M4A/AAC)", "audio_m4a")
        ]
        
        for text, value in formats:
            ttk.Radiobutton(
                format_frame, text=text, variable=self.download_type, value=value
            ).pack(side=tk.LEFT, padx=10, pady=5, anchor=tk.W)

        # --- プログレスバーとステータス ---
        progress_frame = ttk.Frame(main_frame)
        progress_frame.pack(fill=tk.X, padx=5, pady=10)
        self.progress_bar = ttk.Progressbar(progress_frame, orient=tk.HORIZONTAL, length=100, mode='determinate')
        self.progress_bar.pack(fill=tk.X, padx=5, pady=2)
        self.status_label = ttk.Label(progress_frame, text="準備完了")
        self.status_label.pack(fill=tk.X, padx=5, pady=2)

        # --- ボタン ---
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, padx=5, pady=5)
        self.download_button = ttk.Button(button_frame, text="ダウンロード開始", command=self.start_download)
        self.download_button.pack(side=tk.LEFT, fill=tk.X, padx=5, pady=5, expand=True)
        
        self.open_folder_button = ttk.Button(button_frame, text="フォルダを開く", command=self.open_output_folder)
        self.open_folder_button.pack(side=tk.RIGHT, fill=tk.X, padx=5, pady=5, expand=True)

    def choose_output_folder(self):
        """出力先フォルダを選択するダイアログを開きます。"""
        folder_selected = filedialog.askdirectory()
        if folder_selected:
            self.output_path.set(folder_selected)

    def open_output_folder(self):
        """出力先フォルダをエクスプローラー（Finder）で開きます。"""
        path = self.output_path.get()
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":  # macOS
                subprocess.run(["open", path])
            else:  # linux
                subprocess.run(["xdg-open", path])
        except Exception as e:
            self.show_error(f"フォルダを開けませんでした: {e}")

    def progress_hook(self, d):
        """yt-dlpからの進捗情報を受け取りUIを更新します。"""
        if d['status'] == 'downloading':
            # ANSIエスケープシーケンス（カラーコードなど）を除去
            percent_str = re.sub(r'\x1b\[[0-9;]*m', '', d.get('_percent_str', '0.0%'))
            try:
                percent = float(percent_str.replace('%', ''))
            except (ValueError, TypeError):
                percent = 0
            
            total_bytes_str = d.get('_total_bytes_str', 'N/A')
            speed_str = d.get('_speed_str', 'N/A')
            
            self.update_progress(percent)
            self.update_status(f"ダウンロード中: {percent:.1f}% ({total_bytes_str}) @ {speed_str}")

        elif d['status'] == 'finished':
            # 'info_dict' に 'postprocessor' があれば変換処理中
            if d.get('info_dict', {}).get('postprocessor'):
                self.update_status("変換処理中...")
            else:
                self.update_status("ダウンロード完了。ファイル処理中です...")
                self.update_progress(100)

    def start_download(self):
        """ダウンロード処理を開始します。"""
        if self.is_processing:
            messagebox.showwarning("処理中", "現在、別の処理を実行中です。")
            return

        url = self.url.get()
        if not url:
            messagebox.showerror("エラー", "YouTubeのURLを入力してください。")
            return

        download_thread = threading.Thread(target=self.download_thread, daemon=True)
        download_thread.start()

    def download_thread(self):
        """yt-dlpを使用してダウンロードを行うワーカースレッド。"""
        self.set_processing_state(True)
        self.update_status("接続中...")
        self.update_progress(0)

        try:
            file_type, file_format = self.download_type.get().split('_')
            
            # yt-dlpのオプションを設定
            ydl_opts = {
                'progress_hooks': [self.progress_hook],
                'outtmpl': os.path.join(self.output_path.get(), '%(title)s.%(ext)s'),
                'noplaylist': True,
                'nocheckcertificate': True,
            }

            if file_type == 'video':
                # MP4動画 (最高画質を保証する設定)
                ydl_opts['format'] = 'bestvideo+bestaudio/best'
                ydl_opts['merge_output_format'] = 'mp4'
            else: # audio
                # 音声ファイル
                postprocessors = [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': file_format,
                }]
                if file_format == 'mp3':
                    postprocessors[0]['preferredquality'] = '192' # 192kbps
                
                ydl_opts['format'] = 'bestaudio/best'
                ydl_opts['postprocessors'] = postprocessors

            # ダウンロード実行
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url.get()])
            
            self.show_info("完了", "ダウンロードと変換が完了しました。")

        except yt_dlp.utils.DownloadError as e:
            # yt-dlpからのエラーを捕捉
            self.show_error(f"ダウンロードエラー: {e}")
        except Exception as e:
            # その他の予期せぬエラー
            self.show_error(f"予期せぬエラーが発生しました: {e}")
        finally:
            self.set_processing_state(False)

    # --- UI更新用メソッド (スレッドセーフ) ---
    def process_queue(self):
        """UIキューを処理して、メインスレッドでUIを更新します。"""
        try:
            while True:
                task, args = self.ui_queue.get_nowait()
                task(*args)
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.process_queue)

    def set_processing_state(self, is_processing):
        """UIの状態（有効/無効）をスレッドセーフに設定します。"""
        self.ui_queue.put((self._set_processing_state, (is_processing,)))

    def _set_processing_state(self, is_processing):
        self.is_processing = is_processing
        state = tk.DISABLED if is_processing else tk.NORMAL
        self.download_button.config(state=state)
        if not is_processing:
            self.update_status("準備完了")
            self.update_progress(0)

    def update_status(self, text):
        self.ui_queue.put((self._update_status, (text,)))

    def _update_status(self, text):
        self.status_label.config(text=text)

    def update_progress(self, value):
        self.ui_queue.put((self._update_progress, (value,)))

    def _update_progress(self, value):
        self.progress_bar['value'] = value

    def show_error(self, message):
        self.ui_queue.put((messagebox.showerror, ("エラー", message)))

    def show_info(self, title, message):
        self.ui_queue.put((messagebox.showinfo, (title, message)))

if __name__ == '__main__':
    root = tk.Tk()
    app = YouTubeDownloaderApp(root)
    root.mainloop()
