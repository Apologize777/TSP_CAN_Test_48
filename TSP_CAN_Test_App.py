import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
import threading
import os
import sys
from CANTest import CANTest

class TSP_CAN_Test_App:
    def __init__(self, root):
        self.root = root
        self.root.title("TSP CAN Test Application")
        self.root.geometry("1000x800")
        
        # Initialize CAN Test instance
        self.can_test = CANTest()
        
        # Variables
        self.time_wait_var = tk.DoubleVar(value=self.can_test.time_wait_for_server)
        self.dbc_file_var = tk.StringVar()
        self.test_file_var = tk.StringVar()
        self.test_running = False
        self.test_thread = None
        
        # Create widgets
        self.create_widgets()
        
        # Redirect stdout to our text widget
        sys.stdout = TextRedirector(self.output_text, "stdout")
        sys.stderr = TextRedirector(self.output_text, "stderr")
    
    def create_widgets(self):
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Settings Frame
        settings_frame = ttk.LabelFrame(main_frame, text="Test Configuration", padding="10")
        settings_frame.pack(fill=tk.X, pady=5)
        
        # DBC File Selection
        ttk.Label(settings_frame, text="DBC File:").grid(row=0, column=0, sticky=tk.W, pady=2)
        dbc_entry = ttk.Entry(settings_frame, textvariable=self.dbc_file_var, width=60)
        dbc_entry.grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(settings_frame, text="Browse...", command=self.browse_dbc_file).grid(row=0, column=2, pady=2)
        
        # Test Data File Selection
        ttk.Label(settings_frame, text="Test Data File:").grid(row=1, column=0, sticky=tk.W, pady=2)
        test_entry = ttk.Entry(settings_frame, textvariable=self.test_file_var, width=60)
        test_entry.grid(row=1, column=1, padx=5, pady=2)
        ttk.Button(settings_frame, text="Browse...", command=self.browse_test_file).grid(row=1, column=2, pady=2)
        
        # Time Wait Setting
        ttk.Label(settings_frame, text="Server Wait Time (seconds):").grid(row=2, column=0, sticky=tk.W, pady=2)
        time_spin = ttk.Spinbox(settings_frame, from_=1, to=180, increment=1, 
                               textvariable=self.time_wait_var, width=10)
        time_spin.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        
        # Button Frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        self.start_button = ttk.Button(button_frame, text="Start Standard Test", 
                                     command=self.start_standard_test)
        self.start_button.pack(side=tk.LEFT, padx=5)
        
        self.combined_button = ttk.Button(button_frame, text="Start Combined Signal Test", 
                                        command=self.start_combined_test)
        self.combined_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(button_frame, text="Stop Test", 
                                    command=self.stop_test, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        # Output Frame
        output_frame = ttk.LabelFrame(main_frame, text="Test Output", padding="10")
        output_frame.pack(fill=tk.BOTH, expand=True)
        
        self.output_text = scrolledtext.ScrolledText(output_frame, wrap=tk.WORD, state='normal')
        self.output_text.pack(fill=tk.BOTH, expand=True)
        
        # Progress Frame
        progress_frame = ttk.Frame(main_frame)
        progress_frame.pack(fill=tk.X, pady=5)
        
        self.progress_label = ttk.Label(progress_frame, text="Ready")
        self.progress_label.pack(side=tk.LEFT)
        
        self.progress = ttk.Progressbar(progress_frame, orient=tk.HORIZONTAL, length=200, mode='determinate')
        self.progress.pack(side=tk.RIGHT, expand=True, fill=tk.X)
    
    def browse_dbc_file(self):
        filename = filedialog.askopenfilename(
            title="Select DBC File",
            filetypes=(("DBC files", "*.dbc"), ("All files", "*.*")))
        if filename:
            self.dbc_file_var.set(filename)
    
    def browse_test_file(self):
        filename = filedialog.askopenfilename(
            title="Select Test Data File",
            filetypes=(("Excel files", "*.xlsx;*.xls"), ("All files", "*.*")))
        if filename:
            self.test_file_var.set(filename)
    
    def validate_inputs(self):
        if not self.dbc_file_var.get():
            messagebox.showerror("Error", "Please select a DBC file first!")
            return False
            
        if not os.path.exists(self.dbc_file_var.get()):
            messagebox.showerror("Error", f"DBC file not found: {self.dbc_file_var.get()}")
            return False
            
        if not self.test_file_var.get():
            messagebox.showerror("Error", "Please select a test data file first!")
            return False
            
        if not os.path.exists(self.test_file_var.get()):
            messagebox.showerror("Error", f"Test data file not found: {self.test_file_var.get()}")
            return False
            
        try:
            wait_time = float(self.time_wait_var.get())
            if wait_time <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Wait time must be a positive number!")
            return False
            
        return True
    
    def start_standard_test(self):
        if not self.validate_inputs():
            return
            
        self.prepare_for_test()
        self.can_test.set_time_wait_for_server(float(self.time_wait_var.get()))
        
        self.test_thread = threading.Thread(
            target=self.run_standard_test,
            daemon=True
        )
        self.test_thread.start()
    
    def start_combined_test(self):
        if not self.validate_inputs():
            return
            
        self.prepare_for_test()
        self.can_test.set_time_wait_for_server(float(self.time_wait_var.get()))
        
        self.test_thread = threading.Thread(
            target=self.run_combined_test,
            daemon=True
        )
        self.test_thread.start()
    
    def prepare_for_test(self):
        self.test_running = True
        self.start_button.config(state=tk.DISABLED)
        self.combined_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.output_text.config(state='normal')
        self.output_text.delete(1.0, tk.END)
        self.output_text.config(state='disabled')
        self.progress["value"] = 0
        self.update_progress("Initializing test...")
        
        # Load files
        self.can_test.read_test_data(self.test_file_var.get())
        self.can_test.load_dbc(self.dbc_file_var.get())
        self.can_test.connect_tsmaster()
    
    def run_standard_test(self):
        try:
            self.update_progress("Running standard CAN test...")
            self.can_test.run_can_test()
            self.update_progress("Standard test completed successfully")
        except Exception as e:
            self.write_output(f"Error during standard test: {str(e)}")
            self.update_progress(f"Standard test failed: {str(e)}", error=True)
        finally:
            self.test_completed()
    
    def run_combined_test(self):
        try:
            self.update_progress("Running combined signal test...")
            self.can_test.run_can_test_combined_signal()
            self.update_progress("Combined signal test completed successfully")
        except Exception as e:
            self.write_output(f"Error during combined signal test: {str(e)}")
            self.update_progress(f"Combined signal test failed: {str(e)}", error=True)
        finally:
            self.test_completed()
    
    def stop_test(self):
        if self.test_running and messagebox.askyesno(
            "Confirm Stop", 
            "Are you sure you want to stop the current test?"
        ):
            self.test_running = False
            self.update_progress("Test stopped by user")
            self.can_test.stop_tsmaster_cyclic_can_message()
            self.can_test.Close_Paas_connection()
            self.write_output("Test stopped by user")
    
    def test_completed(self):
        self.test_running = False
        self.root.after(0, self.enable_buttons)
        
        # Generate summary if test completed (not stopped)
        if hasattr(self.can_test, 'result'):
            try:
                result_file = os.path.join(self.can_test.curpath, 'TSP_CAN_Test_Result',"test_data", "TSP_CAN_Test_result_all.xlsx")
                f = self.can_test.add_summary(result_file)
                self.write_output(f"Test summary saved to: {f if f else 'N/A'}")
            except Exception as e:
                self.write_output(f"Error generating summary: {str(e)}")
    
    def enable_buttons(self):
        self.start_button.config(state=tk.NORMAL)
        self.combined_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
    
    def write_output(self, message):
        self.output_text.config(state='normal')
        self.output_text.insert(tk.END, message + "\n")
        self.output_text.config(state='disabled')
        self.output_text.see(tk.END)
    
    def update_progress(self, message, error=False):
        self.progress_label.config(
            text=message,
            foreground="red" if error else "black"
        )
        self.root.update_idletasks()
    
    def on_closing(self):
        if self.test_running:
            if messagebox.askokcancel("Quit", "Test is still running. Are you sure you want to quit?"):
                self.stop_test()
                self.root.destroy()
        else:
            self.root.destroy()

class TextRedirector:
    def __init__(self, widget, tag="stdout"):
        self.widget = widget
        self.tag = tag
    
    def write(self, str):
        self.widget.config(state='normal')
        self.widget.insert(tk.END, str, (self.tag,))
        self.widget.config(state='disabled')
        self.widget.see(tk.END)
        self.widget.update_idletasks()
    
    def flush(self):
        pass

if __name__ == "__main__":
    root = tk.Tk()
    app = TSP_CAN_Test_App(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()