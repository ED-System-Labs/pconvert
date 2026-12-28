"""Notes: things todo and/or fix"""
#This checks for cbz but we need to detect CBZ and CBZ files, fix this

import zipfile
import tkinter as tk
from tkinter import filedialog, Listbox, END, Frame
from PIL import Image, ImageTk
import io
import os

class ComicReaderApp:
    def __init__(self, root):
        # Dark theme colors
        self.dark_bg = "#2e2e2e"      # dark gray background
        self.dark_fg = "#ffffff"      # white text
        self.highlight_bg = "#555555" # selection/active highlight
        
        self.root = root
        self.root.title("Python Comic Reader")
        self.root.geometry("1000x700")
        self.root.configure(bg=self.dark_bg)
        
        # Comic variables
        self.cbz_files = []
        self.current_comic_index = -1
        self.current_images = []
        self.current_page_index = 0
        self.zoom = 1.0  # Zoom factor
        
        # Left frame: File list and load button
        self.list_frame = Frame(self.root, bg=self.dark_bg)
        self.list_frame.pack(side=tk.LEFT, fill=tk.Y)
        
        self.load_button = tk.Button(
            self.list_frame, text="Load CBZ Files", command=self.load_cbz_files,
            bg=self.dark_bg, fg=self.dark_fg, activebackground=self.highlight_bg
        )
        self.load_button.pack(fill=tk.X, padx=5, pady=5)
        
        self.file_listbox = Listbox(
            self.list_frame, width=40, bg=self.dark_bg, fg=self.dark_fg,
            selectbackground=self.highlight_bg, selectforeground=self.dark_fg,
            highlightbackground=self.dark_bg
        )
        self.file_listbox.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.file_listbox.bind('<<ListboxSelect>>', self.on_select_comic)
        
        # Right frame: Comic display and controls
        self.display_frame = Frame(self.root, bg=self.dark_bg)
        self.display_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Canvas frame for image and scrollbars
        self.canvas_frame = Frame(self.display_frame, bg=self.dark_bg)
        self.canvas_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        # Create canvas for image display
        self.canvas = tk.Canvas(self.canvas_frame, bg="black")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        
        # Bind mouse click and wheel events for navigation
        self.canvas.bind("<Button-1>", self.canvas_click)
        self.canvas.bind("<MouseWheel>", self.on_mousewheel)  # Windows
        # For Linux, you might add:
        # self.canvas.bind("<Button-4>", lambda e: self.prev_page())
        # self.canvas.bind("<Button-5>", lambda e: self.next_page())
        
        # Create scrollbars with dark colors
        self.v_scroll = tk.Scrollbar(
            self.canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview,
            bg=self.dark_bg, troughcolor=self.dark_bg, activebackground=self.highlight_bg
        )
        self.v_scroll.grid(row=0, column=1, sticky="ns")
        
        self.h_scroll = tk.Scrollbar(
            self.canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview,
            bg=self.dark_bg, troughcolor=self.dark_bg, activebackground=self.highlight_bg
        )
        self.h_scroll.grid(row=1, column=0, sticky="ew")
        self.canvas.configure(yscrollcommand=self.v_scroll.set, xscrollcommand=self.h_scroll.set)
        
        # Make the canvas_frame expandable
        self.canvas_frame.rowconfigure(0, weight=1)
        self.canvas_frame.columnconfigure(0, weight=1)
        
        # Control frame: Navigation and zoom buttons, placed under the comic
        self.control_frame = Frame(self.display_frame, bg=self.dark_bg)
        self.control_frame.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.prev_page_btn = tk.Button(
            self.control_frame, text="Previous Page", command=self.prev_page,
            bg=self.dark_bg, fg=self.dark_fg, activebackground=self.highlight_bg
        )
        self.prev_page_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        self.next_page_btn = tk.Button(
            self.control_frame, text="Next Page", command=self.next_page,
            bg=self.dark_bg, fg=self.dark_fg, activebackground=self.highlight_bg
        )
        self.next_page_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        self.zoom_out_btn = tk.Button(
            self.control_frame, text="Zoom Out", command=self.zoom_out,
            bg=self.dark_bg, fg=self.dark_fg, activebackground=self.highlight_bg
        )
        self.zoom_out_btn.pack(side=tk.RIGHT, padx=5, pady=5)
        
        self.zoom_in_btn = tk.Button(
            self.control_frame, text="Zoom In", command=self.zoom_in,
            bg=self.dark_bg, fg=self.dark_fg, activebackground=self.highlight_bg
        )
        self.zoom_in_btn.pack(side=tk.RIGHT, padx=5, pady=5)
        
        # Keep reference to the displayed image
        self.canvas_image = None
        self.photo = None

    def load_cbz_files(self):
        files = filedialog.askopenfilenames(title="Select CBZ Files", filetypes=[("CBZ files", "*.cbz *.cbr")])
        if files:
            self.cbz_files = list(files)
            self.file_listbox.delete(0, END)
            for file in self.cbz_files:
                self.file_listbox.insert(END, os.path.basename(file))
            self.file_listbox.select_set(0)
            self.on_select_comic()

    def on_select_comic(self, event=None):
        selection = self.file_listbox.curselection()
        if selection:
            self.current_comic_index = selection[0]
            self.zoom = 1.0  # reset zoom when switching comics
            self.open_cbz(self.cbz_files[self.current_comic_index])

    def open_cbz(self, filepath):
        self.current_images = []
        self.current_page_index = 0
        
        try:
            with zipfile.ZipFile(filepath, 'r') as cbz:
                image_files = sorted(
                    [f for f in cbz.namelist() if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif'))]
                )
                for image_file in image_files:
                    data = cbz.read(image_file)
                    image = Image.open(io.BytesIO(data))
                    self.current_images.append(image)
            if self.current_images:
                self.show_page(0)
                self.root.title(f"Viewing: {filepath}")
            else:
                print("No images found in this CBZ file.")
        except Exception as e:
            print("Error opening CBZ file:", e)

    def show_page(self, page_index):
        if self.current_images and 0 <= page_index < len(self.current_images):
            self.current_page_index = page_index
            self.display_current_image()

    def display_current_image(self):
        image = self.current_images[self.current_page_index]
        # Calculate new dimensions based on zoom factor
        new_width = int(image.width * self.zoom)
        new_height = int(image.height * self.zoom)
        resized = image.resize((new_width, new_height), Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(resized)
        
        # Clear canvas and update scroll region to image dimensions
        self.canvas.delete("all")
        self.canvas.config(scrollregion=(0, 0, new_width, new_height))
        
        # Place the image at the center of the scroll region
        self.canvas_image = self.canvas.create_image(new_width/2, new_height/2, image=self.photo, anchor="center")
        
        # Center the view within the canvas
        self.canvas.update_idletasks()
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        # Calculate fraction to center the view
        # If the image is larger than the canvas, the center fraction is:
        x_center_frac = max((new_width - canvas_width) / 2 / new_width, 0)
        y_center_frac = max((new_height - canvas_height) / 2 / new_height, 0)
        self.canvas.xview_moveto(x_center_frac)
        self.canvas.yview_moveto(y_center_frac)

    def prev_page(self):
        if self.current_page_index > 0:
            self.current_page_index -= 1
            self.display_current_image()

    def next_page(self):
        if self.current_page_index + 1 < len(self.current_images):
            self.current_page_index += 1
            self.display_current_image()

    def zoom_in(self):
        self.zoom *= 1.25  # Increase zoom by 25%
        self.display_current_image()

    def zoom_out(self):
        self.zoom /= 1.25  # Decrease zoom accordingly
        self.display_current_image()

    def canvas_click(self, event):
        """Click on the canvas: if clicked on left half, go back; right half, go forward."""
        canvas_width = self.canvas.winfo_width()
        if event.x < canvas_width / 2:
            self.prev_page()
        else:
            self.next_page()

    def on_mousewheel(self, event):
        """Use mouse wheel to navigate pages.
           On Windows, event.delta is positive for up, negative for down."""
        if event.delta > 0:
            self.prev_page()
        elif event.delta < 0:
            self.next_page()

if __name__ == "__main__":
    root = tk.Tk()
    app = ComicReaderApp(root)
    root.mainloop()
