import os
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

class EpubFixerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EPUB / XHTML タグエラー検出＆自動修正ツール")
        self.root.geometry("650x500")
        self.root.configure(padx=15, pady=15)

        # ファイル選択エリア
        file_frame = tk.Frame(root)
        file_frame.pack(fill=tk.X, pady=(0, 10))

        tk.Label(file_frame, text="対象EPUB:").pack(side=tk.LEFT)
        self.file_path_var = tk.StringVar()
        self.entry_path = tk.Entry(file_frame, textvariable=self.file_path_var, width=50)
        self.entry_path.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)

        btn_browse = tk.Button(file_frame, text="参照...", command=self.select_file)
        btn_browse.pack(side=tk.LEFT)

        # オプションエリア
        opt_frame = tk.Frame(root)
        opt_frame.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(opt_frame, text="修復パーサー:").pack(side=tk.LEFT)
        self.parser_var = tk.StringVar(value="html.parser")
        tk.Radiobutton(opt_frame, text="HTML柔軟モード (EPUB本文のタグ交差修復に推奨)", variable=self.parser_var, value="html.parser").pack(side=tk.LEFT, padx=5)
        tk.Radiobutton(opt_frame, text="XML厳格モード", variable=self.parser_var, value="lxml-xml").pack(side=tk.LEFT, padx=5)

        # 実行ボタンエリア
        btn_frame = tk.Frame(root)
        btn_frame.pack(fill=tk.X, pady=(0, 10))

        self.btn_check = tk.Button(btn_frame, text="1. EPUB内のエラーを全件チェック", command=self.check_epub, width=28, bg="#e1f5fe")
        self.btn_check.pack(side=tk.LEFT, padx=(0, 10))

        self.btn_fix = tk.Button(btn_frame, text="2. エラー箇所を自動修正して別名保存", command=self.fix_epub, width=30, bg="#c8e6c9")
        self.btn_fix.pack(side=tk.LEFT)

        # ログ出力エリア
        tk.Label(root, text="実行ログ:").pack(anchor=tk.W)
        self.log_area = scrolledtext.ScrolledText(root, height=20, state='disabled', font=("Consolas", 10))
        self.log_area.pack(fill=tk.BOTH, expand=True, pady=(5, 0))

    def log(self, message):
        self.log_area.configure(state='normal')
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.log_area.configure(state='disabled')
        self.root.update_idletasks()

    def clear_log(self):
        self.log_area.configure(state='normal')
        self.log_area.delete(1.0, tk.END)
        self.log_area.configure(state='disabled')

    def select_file(self):
        file_path = filedialog.askopenfilename(
            title="修復するEPUBファイルを選択",
            filetypes=[
                ("EPUBファイル", ("*.epub", "*.EPUB", "*.epub.zip")),
                ("すべてのファイル", "*.*")
            ]
        )
        if file_path:
            self.file_path_var.set(file_path)
            self.clear_log()
            self.log(f"ファイルを選択しました:\n{file_path}\n")

    def is_target_xml(self, filename):
        ext = os.path.splitext(filename)[1].lower()
        return ext in ['.xhtml', '.html', '.htm', '.xml', '.opf', '.ncx']

    def check_epub(self):
        input_file = self.file_path_var.get()
        if not input_file or not os.path.exists(input_file):
            messagebox.showwarning("警告", "有効なEPUBファイルを選択してください。")
            return

        self.clear_log()
        self.log("--- EPUB内部の構文スキャンを開始 ---")
        error_count = 0

        try:
            with zipfile.ZipFile(input_file, 'r') as zin:
                for item in zin.infolist():
                    if self.is_target_xml(item.filename):
                        data = zin.read(item.filename)
                        try:
                            ET.fromstring(data)
                        except ET.ParseError as e:
                            error_count += 1
                            line, col = e.position
                            self.log(f"❌ エラー検出: {item.filename}")
                            self.log(f"   場所: {line}行目, {col}列目付近")
                            self.log(f"   詳細: {e}\n")

            if error_count == 0:
                self.log("✅ スキャン完了: すべてのXHTML/XMLファイルは正常です！")
            else:
                self.log(f"⚠️ 合計 {error_count} 個のファイルで構文エラーが見つかりました。")

        except zipfile.BadZipFile:
            self.log("❌ エラー: 有効なEPUB（ZIP）ファイルではありません。")
        except Exception as e:
            self.log(f"❌ 予期せぬエラー: {e}")

    def fix_epub(self):
        input_file = self.file_path_var.get()
        if not input_file or not os.path.exists(input_file):
            messagebox.showwarning("警告", "有効なEPUBファイルを選択してください。")
            return

        base, ext = os.path.splitext(input_file)
        default_out = f"{base}_fixed{ext}"
        output_file = filedialog.asksaveasfilename(
            title="修正後のEPUB保存先",
            initialfile=os.path.basename(default_out),
            initialdir=os.path.dirname(input_file),
            defaultextension=".epub",
            filetypes=[("EPUBファイル", "*.epub")]
        )
        if not output_file:
            return

        self.clear_log()
        self.log("--- EPUBの修復処理を開始 ---")
        parser_mode = self.parser_var.get()
        fixed_files = 0
        remaining_errors = 0

        try:
            with zipfile.ZipFile(input_file, 'r') as zin:
                with zipfile.ZipFile(output_file, 'w') as zout:
                    # EPUB仕様準拠: mimetypeは必ず先頭に無圧縮(ZIP_STORED)で格納
                    if 'mimetype' in zin.namelist():
                        zout.writestr('mimetype', zin.read('mimetype'), compress_type=zipfile.ZIP_STORED)

                    for item in zin.infolist():
                        if item.filename == 'mimetype':
                            continue

                        data = zin.read(item.filename)

                        if self.is_target_xml(item.filename):
                            try:
                                # エラーがないかチェック
                                ET.fromstring(data)
                                # 正常ならそのまま書き出し
                                zout.writestr(item, data)
                            except ET.ParseError as e:
                                self.log(f"🔧 修復中: {item.filename} ({e})")
                                text = data.decode('utf-8', errors='replace')
                                
                                # BeautifulSoupでタグ構造を修復
                                soup = BeautifulSoup(text, parser_mode)
                                fixed_text = str(soup)

                                # XML宣言が消えていたら補完（EPUBリーダー対策）
                                if not fixed_text.lstrip().startswith('<?xml'):
                                    fixed_text = '<?xml version="1.0" encoding="utf-8"?>\n' + fixed_text

                                fixed_bytes = fixed_text.encode('utf-8')
                                zout.writestr(item.filename, fixed_bytes, compress_type=zipfile.ZIP_DEFLATED)
                                fixed_files += 1

                                # 再検証
                                try:
                                    ET.fromstring(fixed_bytes)
                                    self.log(f"   ✅ 修復成功: 構文エラー解消")
                                except ET.ParseError as re_err:
                                    remaining_errors += 1
                                    self.log(f"   ⚠️ 警告: まだエラーが残っています -> {re_err}")
                        else:
                            # 画像やCSSなどはそのままコピー
                            zout.writestr(item, data)

            self.log(f"\n--- 処理完了 ---")
            self.log(f"保存先: {output_file}")
            self.log(f"修復したファイル数: {fixed_files} 件")

            if remaining_errors == 0:
                messagebox.showinfo("完了", f"EPUBの修復が完了しました！\n（修復ファイル数: {fixed_files}件）")
            else:
                messagebox.showwarning("一部エラー残存", f"修復を実行しましたが、{remaining_errors}件のファイルにエラーが残っています。ログを確認してください。")

        except Exception as e:
            self.log(f"❌ 処理中にエラーが発生しました: {e}")
            messagebox.showerror("エラー", f"処理中にエラーが発生しました:\n{e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = EpubFixerApp(root)
    root.mainloop()
