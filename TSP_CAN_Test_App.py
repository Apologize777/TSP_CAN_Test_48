from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
import threading
import os
import sys
import subprocess
import queue
from CANTest import CANTest

class TSP_CAN_Test_App:
    def __init__(self, root):
        self.root = root
        self.root.title("TSP CAN Test")
        self.root.geometry("800x600")
        self.log_queue = queue.Queue()
        self.can_test = CANTest(log_queue=self.log_queue)
        
        # Set up periodic log checking
        self.log_check_interval = 100  # ms
        self.after_id = self.root.after(self.log_check_interval, self.process_log_queue)
        # Initialize CAN Test instance
        # self.can_test = CANTest()
        self.result_file_path = self.can_test.output_path
        self.resultfile = None  # To store the result file object
        # Variables
        self.time_wait_var = tk.DoubleVar(value=self.can_test.time_wait_for_server)
        self.vin_var = tk.StringVar(value=self.can_test.vin)  # Default VIN
        self.dbc_file_var = tk.StringVar()
        self.test_file_var = tk.StringVar()
        self.test_running = False
        self.test_thread = None
        self.auto_scroll = True
        # Create widgets
        self.create_widgets()
        
        # Redirect stdout to our text widget
        sys.stdout = TextRedirector(self.output_text, "stdout")
        sys.stderr = TextRedirector(self.output_text, "stderr")
        self.root.after(1000, self.check_test_thread)  # Start thread monitoring
        self.shutdown_flag = False
        
    def check_test_thread(self):
        if self.shutdown_flag or not self.test_running:
            return
        """Monitor test thread status"""
        if self.test_thread and not self.test_thread.is_alive():
            self.test_completed()
        self.root.after(1000, self.check_test_thread)

    def process_log_queue(self):
        """Process log messages from the queue"""
        if self.shutdown_flag:
            return
        try:
            while True:
                try:
                    record = self.log_queue.get_nowait()
                    self.root.after(0, self.display_log_record, record)
                except queue.Empty:
                    break
        except Exception as e:
            self.root.after(0, self.write_output, f"Log queue error: {str(e)}")
        finally:
            if not self.shutdown_flag:
                self.after_id = self.root.after(self.log_check_interval, self.process_log_queue)
    
    def display_log_record(self, record):
        """Display a log record in the GUI with appropriate formatting"""
        # Create formatted message
        log_time = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
        log_msg = f"[{log_time}] {record.getMessage()}"
        
        # Write to GUI with level-appropriate formatting
        self.output_text.config(state='normal')
        
        # Configure tags for different log levels
        self.output_text.tag_config('INFO', foreground='black')
        self.output_text.tag_config('DEBUG', foreground='gray')
        self.output_text.tag_config('WARNING', foreground='orange')
        self.output_text.tag_config('ERROR', foreground='red')
        self.output_text.tag_config('CRITICAL', foreground='red', underline=1)
        
        self.output_text.insert(tk.END, log_msg + '\n', (record.levelname,))
        self.output_text.config(state='disabled')
        
        # Auto-scroll if enabled
        if self.auto_scroll:
            self.output_text.see(tk.END)

    def check_log_queue(self):
        """Check for new log messages and display them"""
        while True:
            try:
                record = self.log_queue.get_nowait()
                self.write_output(record.getMessage())
            except queue.Empty:
                break
        
        # Check again in 100ms
        self.after_id = self.root.after(100, self.check_log_queue)
    
    def write_output(self, message):
        self.root.after(0, self._write_output, message)

    def _write_output(self, message):
        self.output_text.config(state='normal')
        self.output_text.insert(tk.END, message + "\n")
        self.output_text.config(state='disabled')
        self.output_text.see(tk.END)
        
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
        ttk.Label(settings_frame, text="Server Wait Time (sec):").grid(row=2, column=0, sticky=tk.W, pady=2)
        time_spin = ttk.Spinbox(settings_frame, from_=1, to=180, increment=1, 
                               textvariable=self.time_wait_var, width=10)
        time_spin.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)

        # Add VIN input field 
        ttk.Label(settings_frame, text="VIN:").grid(row=3, column=0, sticky=tk.W, pady=2)
        vin_entry = ttk.Entry(settings_frame, textvariable=self.vin_var, width=20)
        vin_entry.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)

        # Button Frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        # self.start_button = ttk.Button(button_frame, text="Start Standard Test", 
        #                              command=self.start_standard_test)
        # self.start_button.pack(side=tk.LEFT, padx=5)
        
        # self.combined_button = ttk.Button(button_frame, text="Start Combined Signal Test", 
        #                                 command=self.start_combined_test)
        # self.combined_button.pack(side=tk.LEFT, padx=5)
        
        self.test_all_button = ttk.Button(button_frame, text="Start TSP CAN Test", 
                                        command=self.start_test_all)
        self.test_all_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(button_frame, text="Stop Test", 
                                    command=self.stop_test, state=tk.DISABLED)
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        # Summary Button (initially disabled)
        self.summary_button = ttk.Button(button_frame, text="Open Test Result Folder", 
                                       command=self.open_summary, state=tk.DISABLED)
        self.summary_button.pack(side=tk.LEFT, padx=5)
        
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
        
    def open_summary(self):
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
    
    def start_test_all(self):
        if not self.validate_inputs():
            return
            
        self.prepare_for_test()
        self.can_test.set_time_wait_for_server(float(self.time_wait_var.get()))
        self.can_test.set_vin(self.vin_var.get())
        self.test_thread = threading.Thread(
            target=self.run_test_all,
            daemon=True
        )
        self.test_thread.start()
    
    def prepare_for_test(self):
        self.test_running = True
        # self.start_button.config(state=tk.DISABLED)
        # self.combined_button.config(state=tk.DISABLED)
        self.test_all_button.config(state=tk.DISABLED)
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
    
    def run_test_all(self):
        try:
            self.update_progress("Running TSP CAN test...")
            self.can_test.reset_stop_flag() 
            self.can_test.run_test_all()
            self.resultfile = self.can_test.test_result_file
            self.update_progress("TSP CAN service test completed successfully")
        except Exception as e:
            self.write_output(f"Error during TSP CAN service test: {str(e)}")
            self.update_progress(f"TSP CAN service test failed: {str(e)}", error=True)
        finally:
            self.root.after(0, self.test_completed)
    
    def stop_test(self):
        if self.test_running and messagebox.askyesno(
            "Confirm Stop", 
            "Are you sure you want to stop the current test?"
        ):
            try:
                # Signal the test to stop
                self.can_test.stop_test()
                # Wait for thread to finish (with timeout)
                if self.test_thread and self.test_thread.is_alive():
                    self.test_thread.join(timeout=5.0)
                    if self.test_thread.is_alive():
                        self.write_output("Warning: Test thread did not stop cleanly")
                
                self.write_output("Test stopped successfully")
                self.update_progress("Test stopped")
            except Exception as e:
                self.write_output(f"Error stopping test: {str(e)}")
            finally:
                self.cleanup_after_test()

        # self.start_button.config(state=tk.NORMAL)
        # self.combined_button.config(state=tk.NORMAL)

    def test_completed(self):
        if self.shutdown_flag:  # Don't proceed if we're shutting down
            return
        self.test_running = False
        if self.resultfile:
            self.summary_button.config(state=tk.NORMAL)
        else:
            self.summary_button.config(state=tk.DISABLED)
        self.root.after(0, self.cleanup_after_test)

    # def _generate_summary(self):   
    #     # Generate summary if test completed (not stopped)
    #     if hasattr(self.can_test, 'result'):
    #         self.result_file_path = os.path.join(self.can_test.curpath, "TSP_CAN_Test_Result")
    #             # if not os.path.exists(self.result_file_path):
    #             #     os.makedirs(self.result_file_path)
    #         # result_file = os.path.join(self.can_test.curpath, 'TSP_CAN_Test_Result')
    #         # result_file = os.path.join(self.can_test.curpath, 'TSP_CAN_Test_Result',"test_data", "TSP_CAN_Test_result_all.xlsx")
    #         # f = self.can_test.add_summary(result_file)
    #         # self.write_output(f"Test summary saved to: {f if f else 'N/A'}")
    #         # Enable the summary button if we have a valid file
    #         if os.path.exists(self.resultfile):
    #             self.summary_button.config(state=tk.NORMAL)
    #         else:
    #             self.summary_button.config(state=tk.DISABLED)

    def cleanup_after_test(self):
        """Centralized cleanup method"""
        self.test_running = False
        
        # Safe cleanup of test resources
        try:
            if hasattr(self.can_test, 'stop_tsmaster_cyclic_can_message'):
                self.can_test.stop_tsmaster_cyclic_can_message()
            if hasattr(self.can_test, 'disconnect_tsmaster'):
                self.can_test.disconnect_tsmaster()
            if hasattr(self.can_test, 'Close_Paas_connection'):
                self.can_test.Close_Paas_connection()
            # Ensure test thread is stopped
            if self.test_thread and self.test_thread.is_alive():
                self.test_thread.join(timeout=5.0)
                if self.test_thread.is_alive():
                    self.write_output("Warning: Test thread did not stop cleanly")
        except Exception as e:
            self.write_output(f"Cleanup error: {str(e)}")
        finally:
            self.root.after(0, self.update_ui_after_test)
            
        
    def update_ui_after_test(self):
        """Update UI elements after test completion"""
        self.test_all_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.progress["value"] = 100

    def enable_buttons(self):
        # self.start_button.config(state=tk.NORMAL)
        # self.combined_button.config(state=tk.NORMAL)
        self.test_all_button.config(state=tk.NORMAL)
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
        self.shutdown_flag = True
        if self.test_running:
            if messagebox.askokcancel("Quit", "Test is still running. Are you sure you want to quit?"):
                self.stop_test()
                self.root.after(100, self.safe_destroy)
        else:
            self.safe_destroy()

    def safe_destroy(self):
        """Safe window destruction with final cleanup"""
        try:
            # Cancel any pending after calls
            if hasattr(self, 'after_id'):
                self.root.after_cancel(self.after_id)
            
            # Final cleanup
            self.cleanup_after_test()
            
            # Restore stdout/stderr
            sys.stdout = sys.__stdout__
            sys.stderr = sys.__stderr__
        finally:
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