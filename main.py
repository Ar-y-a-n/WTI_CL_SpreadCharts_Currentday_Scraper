import sys
import re
import pandas as pd
import plotly.graph_objects as go
from playwright.sync_api import sync_playwright

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QDateEdit, QSpinBox, 
                             QPushButton, QScrollArea, QGroupBox, QGridLayout, QMessageBox)
from PyQt5.QtCore import Qt, QDate, QThread, pyqtSignal

MONTH_CODES = {
    1: 'F', 2: 'G', 3: 'H', 4: 'J', 5: 'K', 6: 'M',
    7: 'N', 8: 'Q', 9: 'U', 10: 'V', 11: 'X', 12: 'Z'
}

MONTH_NAMES = {
    1: 'Jan', 2: 'Feb', 3: 'Mar', 4: 'Apr', 5: 'May', 6: 'Jun',
    7: 'Jul', 8: 'Aug', 9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dec'
}

ALLOWED_MONTHS = {
    1: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    3: [3, 6, 9, 12], 
    6: [6, 12],       
    12: [12]          
}

# ==========================================
# Playwright Background Worker Thread
# ==========================================
class ScrapeWorker(QThread):
    progress = pyqtSignal(str)
    finished_single = pyqtSignal(str, list) 
    finished_all = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, codes_to_scrape, fake_year, show_plot=True):
        super().__init__()
        self.codes_to_scrape = codes_to_scrape
        self.fake_year = fake_year
        self.show_plot = show_plot
        self.target_year = self.fake_year - 2

    def run(self):
        try:
            with sync_playwright() as p:
                self.progress.emit("Connecting to Chrome on port 9222...")
                try:
                    browser = p.chromium.connect_over_cdp("http://localhost:9222")
                except Exception:
                    self.error.emit("Failed to connect. Ensure Chrome is running with --remote-debugging-port=9222")
                    return

                if not browser.contexts:
                    self.error.emit("No active browser contexts found.")
                    return
                
                page = browser.contexts[0].pages[0]
                self.progress.emit(f"Connected to tab: {page.url}")

                for code in self.codes_to_scrape:
                    self.progress.emit(f"Scraping data for {code}...")
                    
                    # 1. Locate the correct input box (ignoring the hidden tab-name input)
                    input_locator = page.locator('input[type="text"]:not([id*="chart-tab-name"]):visible').first
                    input_locator.fill(code)

                    # 2. Attempt to explicitly select "Seasonality - stacked"
                    try:
                        dropdown = page.locator('.v-select').first
                        dropdown.click(timeout=3000)
                        page.wait_for_timeout(500) 
                        
                        seasonality_option = page.get_by_text("Seasonality - stacked", exact=True)
                        seasonality_option.click(timeout=3000)
                    except Exception:
                        self.progress.emit("Could not select dropdown automatically; assuming already set.")

                    # 3. Locate and click the Chart button
                    chart_btn = page.locator('button:has-text("Chart")').first
                    
                    with page.expect_response(lambda r: "api" in r.url and r.request.resource_type == "xhr" and r.status == 200, timeout=15000) as response_info:
                        chart_btn.click()

                    response = response_info.value
                    json_data = response.json()
                    
                    csv_filename, colors = self.process_and_save_data(json_data, code)
                    
                    if csv_filename and self.show_plot:
                        self.finished_single.emit(csv_filename, colors)

                self.progress.emit("All scraping tasks completed.")
                self.finished_all.emit()

        except Exception as e:
            self.error.emit(f"An error occurred: {str(e)}")

    def process_and_save_data(self, json_data, code):
        labels = json_data.get('labels', [])
        colors = json_data.get('colors', [])
        raw_data = json_data.get('data', {}).get('result', [])

        if not raw_data:
            self.progress.emit(f"[-] No data returned for {code}")
            return None, None

        df = pd.DataFrame(raw_data)
        
        # 1. Convert to pandas datetime but KEEP the dummy year for calculation
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])

        # 2. Extract the base year dynamically from the contract code itself
        base_match = re.search(r'[A-Z]{2,3}[FGHJKMNQUVXZ](\d{2})', code)
        if base_match:
            base_yy = int(base_match.group(1))
            contract_base_year = 2000 + base_yy if base_yy < 50 else 1900 + base_yy
        else:
            contract_base_year = self.fake_year 

        dynamic_target_year = contract_base_year - 2

        cols_to_keep = ['date']
        rename_dict = {}
        final_colors = []
        target_col_key = None 

        for i, label in enumerate(labels):
            match = re.search(r'[A-Z]{2,3}[FGHJKMNQUVXZ](\d{2})', label)
            if match:
                yy = int(match.group(1))
                year_val = 2000 + yy if yy < 50 else 1900 + yy
                
                # Keep columns that are T-2 or older relative to the contract
                if year_val <= dynamic_target_year:
                    val_col = f'value{i}'
                    if val_col in df.columns:
                        cols_to_keep.append(val_col)
                        rename_dict[val_col] = label
                        
                        if year_val == dynamic_target_year and target_col_key is None:
                            target_col_key = val_col
                        
                        if i < len(colors):
                            final_colors.append(colors[i])
                        else:
                            final_colors.append("#ffffff")

        existing_cols = [c for c in cols_to_keep if c in df.columns]
        df_clean = df[existing_cols].rename(columns=rename_dict).copy()

        # 3. Slice the dataframe for exactly 1 year prior to the target contract's last date
        if target_col_key and target_col_key in rename_dict:
            target_label = rename_dict[target_col_key]
            
            if target_label in df_clean.columns:
                last_valid_idx = df_clean[target_label].last_valid_index()
                
                if last_valid_idx is not None:
                    last_date = df_clean.loc[last_valid_idx, 'date']
                    start_date = last_date - pd.DateOffset(years=1)
                    df_clean = df_clean[df_clean['date'] >= start_date].copy()

        # 4. Clean Data: Forward fill each contract ONLY between its first and last valid dates
        for col in df_clean.columns:
            if col != 'date':
                first_idx = df_clean[col].first_valid_index()
                last_idx = df_clean[col].last_valid_index()
                
                if first_idx is not None and last_idx is not None:
                    df_clean.loc[first_idx:last_idx, col] = df_clean.loc[first_idx:last_idx, col].ffill()

        # 5. Format the date to drop the dummy year for a clean CSV
        if 'date' in df_clean.columns:
            df_clean['date'] = df_clean['date'].dt.strftime('%b %d')

        # 6. Shift the filenames by -2 years to accurately reflect the saved data
        shifted_code = re.sub(
            r'([A-Z]{2,3}[FGHJKMNQUVXZ])(\d{2})',
            lambda m: f"{m.group(1)}{(int(m.group(2)) - 2) % 100:02d}",
            code
        )

        safe_filename = shifted_code.replace('*', '_').replace('+', '_').replace('-', '_')
        csv_filename = f"{safe_filename}.csv"
        df_clean.to_csv(csv_filename, index=False)
        self.progress.emit(f"[+] Saved filtered data to: {csv_filename}")
        
        return csv_filename, final_colors


# ==========================================
# Main GUI Application
# ==========================================
class SpreadPortal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Crude Oil Structure Toolkit - Scraper Edition")
        self.resize(1250, 900)
        
        self.setStyleSheet("""
            QWidget { background-color: #1e1e2e; color: #cdd6f4; font-family: 'Segoe UI'; font-size: 13px; }
            QGroupBox { font-weight: bold; border: 1px solid #45475a; border-radius: 5px; margin-top: 10px; padding-top: 15px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 3px; color: #89b4fa; }
            QSpinBox, QDateEdit { background-color: #181825; border: 1px solid #313244; border-radius: 3px; padding: 4px; color: #a6e3a1; }
            QPushButton { background-color: #89b4fa; color: #11111b; border: none; border-radius: 3px; padding: 5px 12px; font-weight: bold; }
            QPushButton:hover { background-color: #b4befe; }
            QPushButton:pressed { background-color: #74c7ec; }
            QPushButton#plotBtn { background-color: #a6e3a1; }
            QPushButton#plotBtn:hover { background-color: #94e2d5; }
            QPushButton#batchBtn { background-color: #f38ba8; margin-left: 20px;}
            QPushButton#batchBtn:hover { background-color: #f5c2e7; }
            QLabel.code-label { color: #a6e3a1; font-family: 'Consolas', monospace; background-color: #181825; padding: 4px; border: 1px solid #313244; border-radius: 3px; }
            QScrollArea { border: none; }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        settings_group = QGroupBox("Configuration")
        settings_layout = QVBoxLayout()
        
        date_layout = QHBoxLayout()
        date_layout.addWidget(QLabel("Current Date (Fake Input):"))
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate(2020, 7, 17)) 
        date_layout.addWidget(self.date_input)
        date_layout.addStretch()
        
        grid_layout = QGridLayout()
        grid_layout.addWidget(QLabel("Structure Length"), 0, 0)
        grid_layout.addWidget(QLabel("Flies Count"), 0, 1)
        grid_layout.addWidget(QLabel("D-Flies Count"), 0, 2)
        
        self.spins_fly = {}
        self.spins_dfly = {}
        intervals = [(1, "1-Month", 20), (3, "3-Month", 12), (6, "6-Month", 9), (12, "12-Month", 6)]
        
        for row, (interval, name, default_val) in enumerate(intervals, start=1):
            grid_layout.addWidget(QLabel(name), row, 0)
            
            fly_spin = QSpinBox()
            fly_spin.setRange(0, 100)
            fly_spin.setValue(default_val)
            self.spins_fly[interval] = fly_spin
            grid_layout.addWidget(fly_spin, row, 1)
            
            dfly_spin = QSpinBox()
            dfly_spin.setRange(0, 100)
            dfly_spin.setValue(default_val)
            self.spins_dfly[interval] = dfly_spin
            grid_layout.addWidget(dfly_spin, row, 2)

        settings_layout.addLayout(date_layout)
        settings_layout.addLayout(grid_layout)
        
        btn_layout = QHBoxLayout()
        self.btn_generate = QPushButton("Generate Structures")
        self.btn_generate.clicked.connect(self.generate_structures)
        
        self.btn_batch_scrape = QPushButton("Batch Scrape & Save All")
        self.btn_batch_scrape.setObjectName("batchBtn")
        self.btn_batch_scrape.clicked.connect(self.batch_scrape_all)
        self.btn_batch_scrape.setEnabled(False) 
        
        self.status_label = QLabel("Ready")
        
        btn_layout.addWidget(self.btn_generate)
        btn_layout.addWidget(self.btn_batch_scrape)
        btn_layout.addStretch()
        
        settings_layout.addLayout(btn_layout)
        settings_layout.addWidget(self.status_label)
        
        settings_group.setLayout(settings_layout)
        main_layout.addWidget(settings_group)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        
        self.results_container = QWidget()
        self.results_layout = QHBoxLayout(self.results_container)
        
        self.col_flies = QVBoxLayout()
        self.col_dflies = QVBoxLayout()
        
        self.results_layout.addLayout(self.col_flies, 1)
        self.results_layout.addLayout(self.col_dflies, 1)
        
        self.scroll_area.setWidget(self.results_container)
        main_layout.addWidget(self.scroll_area)
        
        self.generated_codes = []
        self.worker = None

        self.generate_structures()

    def get_filtered_contracts(self, current_date, allowed_months, required_count):
        shift = 2 if current_date.day() > 20 else 1
        current_m = current_date.month()
        current_y = current_date.year()
        
        start_month_index = current_m - 1 + shift
        check_y = current_y + (start_month_index // 12)
        check_m = (start_month_index % 12) + 1

        contracts = []
        while len(contracts) < required_count:
            if check_m in allowed_months:
                y_str = str(check_y)[-2:]
                code = f"CL{MONTH_CODES[check_m]}{y_str}"
                name = f"{MONTH_NAMES[check_m]}{y_str}"
                contracts.append({"code": code, "name": name})
            
            check_m += 1
            if check_m > 12:
                check_m = 1
                check_y += 1
                
        return contracts

    def copy_to_clipboard(self, text, btn_reference):
        cb = QApplication.clipboard()
        cb.setText(text)
        btn_reference.setText("Copied!")
        btn_reference.setStyleSheet("background-color: #a6e3a1; color: #11111b;")
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(1000, lambda: self.reset_copy_btn(btn_reference))

    def reset_copy_btn(self, btn):
        btn.setText("Copy")
        btn.setStyleSheet("")

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                self.clear_layout(child.layout())

    def generate_structures(self):
        self.clear_layout(self.col_flies)
        self.clear_layout(self.col_dflies)
        
        self.generated_codes.clear()
        fly_codes_list = []
        dfly_codes_list = []

        intervals = [1, 3, 6, 12]
        current_date = self.date_input.date()

        for gap in intervals:
            allowed = ALLOWED_MONTHS[gap]
            
            # --- Flies ---
            fly_count = self.spins_fly[gap].value()
            if fly_count > 0:
                fly_group = QGroupBox(f"{gap}-Month Flies")
                fly_layout = QGridLayout()
                contracts_fly = self.get_filtered_contracts(current_date, allowed, fly_count + 2)
                
                for i in range(fly_count):
                    c1, c2, c3 = contracts_fly[i], contracts_fly[i+1], contracts_fly[i+2]
                    code = f"{c1['code']}-2*{c2['code']}+{c3['code']}"
                    fly_codes_list.append(code)
                    self.create_row_ui(fly_layout, i, f"{c1['name']} {gap}mo fly:", code)
                    
                fly_group.setLayout(fly_layout)
                self.col_flies.addWidget(fly_group)

            # --- D-Flies ---
            dfly_count = self.spins_dfly[gap].value()
            if dfly_count > 0:
                dfly_group = QGroupBox(f"{gap}-Month D-Flies")
                dfly_layout = QGridLayout()
                contracts_dfly = self.get_filtered_contracts(current_date, allowed, dfly_count + 3)
                
                for i in range(dfly_count):
                    c1, c2, c3, c4 = contracts_dfly[i], contracts_dfly[i+1], contracts_dfly[i+2], contracts_dfly[i+3]
                    code = f"{c1['code']}-3*{c2['code']}+3*{c3['code']}-{c4['code']}"
                    dfly_codes_list.append(code)
                    self.create_row_ui(dfly_layout, i, f"{c1['name']} {gap}mo dfly:", code)
                    
                dfly_group.setLayout(dfly_layout)
                self.col_dflies.addWidget(dfly_group)

        self.col_flies.addStretch()
        self.col_dflies.addStretch()
        
        self.generated_codes = fly_codes_list + dfly_codes_list
        
        if self.generated_codes:
            self.btn_batch_scrape.setEnabled(True)

    def create_row_ui(self, layout, row_idx, label_text, code):
        label = QLabel(label_text)
        code_lbl = QLabel(code)
        code_lbl.setProperty('class', 'code-label')
        code_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        
        btn_copy = QPushButton("Copy")
        btn_copy.clicked.connect(lambda ch, txt=code, b=btn_copy: self.copy_to_clipboard(txt, b))
        
        btn_plot = QPushButton("Plot")
        btn_plot.setObjectName("plotBtn")
        btn_plot.clicked.connect(lambda ch, txt=code: self.scrape_and_plot_single(txt))
        
        layout.addWidget(label, row_idx, 0)
        layout.addWidget(code_lbl, row_idx, 1)
        layout.addWidget(btn_copy, row_idx, 2)
        layout.addWidget(btn_plot, row_idx, 3)

    def scrape_and_plot_single(self, code):
        self.start_worker([code], show_plot=True)

    def batch_scrape_all(self):
        if not self.generated_codes:
            return
        self.start_worker(self.generated_codes, show_plot=False)

    def start_worker(self, codes_list, show_plot):
        fake_year = self.date_input.date().year()
        
        self.worker = ScrapeWorker(codes_list, fake_year, show_plot)
        self.worker.progress.connect(self.update_status)
        self.worker.finished_single.connect(self.plot_plotly)
        self.worker.finished_all.connect(self.worker_done)
        self.worker.error.connect(self.worker_error)
        
        self.btn_batch_scrape.setEnabled(False)
        self.worker.start()

    def update_status(self, msg):
        self.status_label.setText(msg)

    def worker_done(self):
        self.status_label.setText("Ready.")
        self.btn_batch_scrape.setEnabled(True)

    def worker_error(self, err_msg):
        self.status_label.setText(f"Error: {err_msg}")
        QMessageBox.critical(self, "Scraper Error", err_msg)
        self.btn_batch_scrape.setEnabled(True)

    def plot_plotly(self, csv_filename, colors):
        self.status_label.setText(f"Plotting {csv_filename}...")
        df = pd.read_csv(csv_filename)
        fig = go.Figure()

        col_index = 0
        for col in df.columns:
            if col != 'date':
                line_color = colors[col_index] if col_index < len(colors) else None
                fig.add_trace(go.Scatter(
                    x=df['date'], 
                    y=df[col], 
                    mode='lines', 
                    name=col,
                    line=dict(width=1.5, color=line_color),
                    connectgaps=True
                ))
                col_index += 1

        fig.update_layout(
            title=f"Filtered Historical Data: {csv_filename.replace('.csv', '')}",
            xaxis_title="Timeline",
            yaxis_title="Spread Value",
            template="plotly_dark",
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            margin=dict(l=40, r=40, t=80, b=40)
        )
        fig.show()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = SpreadPortal()
    window.show()
    sys.exit(app.exec_())