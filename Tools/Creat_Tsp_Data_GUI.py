import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
import os
import sys
from Creat_Tsp_Data import Creat_Tsp_Data
import threading
import logging
from logging.handlers import QueueHandler
import queue

class DualOutput:
    """Class to redirect stdout/stderr to both GUI and console"""
    def __init__(self, widget, log_queue):
        self.widget = widget
        self.log_queue = log_queue
        self.buffer = ""
    
    def write(self, message):
        if message.strip():
            self.buffer += message
            if '\n' in self.buffer:
                parts = self.buffer.split('\n')
                for part in parts[:-1]:
                    if part.strip():
                        record = logging.LogRecord(
                            name='Creat_Tsp_Data',
                            level=logging.INFO,
                            pathname=__file__,
                            lineno=0,
                            msg=part,
                            args=None,
                            exc_info=None
                        )
                        self.log_queue.put(record)
                self.buffer = parts[-1]
    
    def flush(self):
        if self.buffer.strip():
            record = logging.LogRecord(
                name='Creat_Tsp_Data',
                level=logging.INFO,
                pathname=__file__,
                lineno=0,
                msg=self.buffer,
                args=None,
                exc_info=None
            )
            self.log_queue.put(record)
            self.buffer = ""

class Creat_Tsp_Data_GUI:
    def __init__(self, root):
        self.root = root
        self.root.title("TSP Data Generator")
        self.root.geometry("700x500")
        self.result_file_path = '.'
        # Initialize logging queue
        self.log_queue = queue.Queue()
        
        # Create widgets
        self.create_widgets()
        
        # Redirect stdout/stderr
        sys.stdout = DualOutput(self.output_text, self.log_queue)
        sys.stderr = DualOutput(self.output_text, self.log_queue)
        
        # Start log monitor
        self.monitor_log_queue()
       
    def open_result(self):
        if self.result_file_path and os.path.exists(self.result_file_path):
            try:
                if sys.platform == "win32":
                    os.startfile(self.result_file_path)
                elif sys.platform == "darwin":
                    subprocess.run(["open", self.result_file_path])
                else:
                    subprocess.run(["xdg-open", self.result_file_path])
            except Exception as e:
                messagebox.showerror("Error", f"Could not open summary file: {str(e)}")
        else:
            messagebox.showwarning("Warning", "No summary file available or file was moved")

    def create_widgets(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # File selection frame
        file_frame = ttk.LabelFrame(main_frame, text="File Selection", padding="10")
        file_frame.pack(fill=tk.X, pady=5)
        
        # DBC File
        ttk.Label(file_frame, text="DBC File:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.dbc_entry = ttk.Entry(file_frame, width=60)
        self.dbc_entry.grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(file_frame, text="Browse...", command=lambda: self.browse_file(self.dbc_entry)).grid(row=0, column=2, pady=2)
        
        # Company XLSX
        ttk.Label(file_frame, text="Company XLSX:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.company_entry = ttk.Entry(file_frame, width=60)
        self.company_entry.grid(row=1, column=1, padx=5, pady=2)
        ttk.Button(file_frame, text="Browse...", command=lambda: self.browse_file(self.company_entry, [("Excel files", "*.xlsx")])).grid(row=1, column=2, pady=2)
        
        # Interface XLSX
        ttk.Label(file_frame, text="Interface XLSX:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.interface_entry = ttk.Entry(file_frame, width=60)
        self.interface_entry.grid(row=2, column=1, padx=5, pady=2)
        ttk.Button(file_frame, text="Browse...", command=lambda: self.browse_file(self.interface_entry, [("Excel files", "*.xls")])).grid(row=2, column=2, pady=2)
        
        # Button frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        self.generate_btn = ttk.Button(button_frame, text="Generate TSP Data", command=self.start_generation)
        self.generate_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = ttk.Button(button_frame, text="Stop", command=self.stop_generation, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        self.open_result_btn = ttk.Button(button_frame, text="Open Result Folder", command=self.open_result, state=tk.DISABLED)
        self.open_result_btn.pack(side=tk.LEFT, padx=5)
        
        # Output frame
        output_frame = ttk.LabelFrame(main_frame, text="Output", padding="10")
        output_frame.pack(fill=tk.BOTH, expand=True)
        
        self.output_text = scrolledtext.ScrolledText(output_frame, wrap=tk.WORD, state='normal')
        self.output_text.pack(fill=tk.BOTH, expand=True)
        
        # Configure tags for different log levels
        self.output_text.tag_config('INFO', foreground='black')
        self.output_text.tag_config('WARNING', foreground='orange')
        self.output_text.tag_config('ERROR', foreground='red')
    
    def browse_file(self, entry_widget, filetypes=None):
        if filetypes is None:
            filetypes = [("DBC files", "*.dbc"), ("All files", "*.*")]
        
        filename = filedialog.askopenfilename(filetypes=filetypes)
        if filename:
            entry_widget.delete(0, tk.END)
            entry_widget.insert(0, filename)
    
    def start_generation(self):
        # Validate inputs
        if not all([self.dbc_entry.get(), self.company_entry.get(), self.interface_entry.get()]):
            messagebox.showerror("Error", "Please select all required files")
            return
        
        # Disable generate button and enable stop button
        self.generate_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.open_result_btn.config(state=tk.DISABLED)
        self.output_text.config(state='normal')
        self.output_text.delete(1.0, tk.END)
        self.output_text.config(state='disabled')
        
        # Start generation in a separate thread
        self.generation_thread = threading.Thread(
            target=self.run_generation,
            daemon=True
        )
        self.generation_thread.start()
    
    def run_generation(self):
        try:
            # Initialize with selected files
            tsp_generator = Creat_Tsp_Data(log_queue=self.log_queue)
            tsp_generator.dbc_file = self.dbc_entry.get()
            tsp_generator.company_xlsx = self.company_entry.get()
            tsp_generator.interface_xlsx = self.interface_entry.get()
            
            # Run the main process
            print(f"Starting TSP data generation with:")
            print(f"DBC File: {tsp_generator.dbc_file}")
            print(f"Company XLSX: {tsp_generator.company_xlsx}")
            print(f"Interface XLSX: {tsp_generator.interface_xlsx}")
            
            tsp_generator.main()
            
            print("TSP data generation completed successfully!")
            messagebox.showinfo("Success", "TSP data generation completed")
            
        except Exception as e:
            print(f"Error during generation: {str(e)}")
            messagebox.showerror("Error", f"Generation failed: {str(e)}")
        finally:
            self.root.after(0, self.generation_completed)
    
    def stop_generation(self):
        if messagebox.askyesno("Confirm", "Are you sure you want to stop the generation process?"):
            # This is a gentle stop - the thread will need to check for stop conditions
            print("Generation process stopped by user")
            self.generation_completed()
    
    def generation_completed(self):
        self.generate_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.open_result_btn.config(state=tk.NORMAL)
        if hasattr(self, 'generation_thread') and self.generation_thread.is_alive():
            self.generation_thread.join(timeout=1.0)
    
    def monitor_log_queue(self):
        """Check for new log messages and display them in the GUI"""
        while True:
            try:
                record = self.log_queue.get_nowait()
                self.display_log_record(record)
            except queue.Empty:
                break
        
        # Check again in 100ms
        self.root.after(100, self.monitor_log_queue)
    
    def display_log_record(self, record):
        """Display a log record in the output text widget"""
        self.output_text.config(state='normal')
        self.output_text.insert(tk.END, record.getMessage() + "\n", (record.levelname,))
        self.output_text.config(state='disabled')
        self.output_text.see(tk.END)
    
    def on_closing(self):
        if hasattr(self, 'generation_thread') and self.generation_thread.is_alive():
            if messagebox.askokcancel("Quit", "Generation is running. Are you sure you want to quit?"):
                self.root.destroy()
        else:
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = Creat_Tsp_Data_GUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()