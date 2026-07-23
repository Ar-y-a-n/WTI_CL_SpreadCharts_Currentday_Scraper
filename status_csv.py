import sys
import os
import calendar
import pandas as pd
import plotly.graph_objects as go
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QDateEdit, QSpinBox, 
                             QPushButton, QScrollArea, QGroupBox, QGridLayout, QMessageBox)
from PyQt5.QtCore import Qt, QDate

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

class SmartSpreadScanner(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Spread Scanner & Plotter")
        self.resize(1350, 850)
        
        self.setStyleSheet("""
            QWidget { background-color: #1e1e2e; color: #cdd6f4; font-family: 'Segoe UI'; font-size: 13px; }
            QGroupBox { font-weight: bold; border: 1px solid #45475a; border-radius: 5px; margin-top: 10px; padding-top: 15px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 3px; color: #89b4fa; }
            QSpinBox, QDateEdit { background-color: #181825; border: 1px solid #313244; border-radius: 3px; padding: 4px; color: #a6e3a1; }
            QPushButton { background-color: #89b4fa; color: #11111b; border: none; border-radius: 3px; padding: 5px 12px; font-weight: bold; }
            QPushButton:hover { background-color: #b4befe; }
            QPushButton:pressed { background-color: #74c7ec; }
            QPushButton:disabled { background-color: #45475a; color: #7f849c; }
            QLabel.code-label { color: #a6e3a1; font-family: 'Consolas', monospace; background-color: #181825; padding: 4px; border: 1px solid #313244; border-radius: 3px; }
            QScrollArea { border: none; }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # --- Top Settings Panel ---
        settings_group = QGroupBox("Configuration")
        settings_layout = QVBoxLayout()
        
        date_layout = QHBoxLayout()
        date_layout.addWidget(QLabel("Current Date (PROPER Input):"))
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate.currentDate()) 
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
        
        self.btn_generate = QPushButton("Generate & Scan Folder")
        self.btn_generate.setStyleSheet("background-color: #a6e3a1; color: #11111b;")
        self.btn_generate.clicked.connect(self.generate_structures)
        settings_layout.addWidget(self.btn_generate)
        
        settings_group.setLayout(settings_layout)
        main_layout.addWidget(settings_group)

        # --- Results Area ---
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

    def copy_to_clipboard(self, text, btn_reference, msg="Copied!"):
        cb = QApplication.clipboard()
        cb.setText(text)
        original_text = btn_reference.text()
        btn_reference.setText(msg)
        btn_reference.setStyleSheet("background-color: #a6e3a1; color: #11111b;")
        
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(1000, lambda: self.reset_btn(btn_reference, original_text))

    def reset_btn(self, btn, original_text):
        btn.setText(original_text)
        btn.setStyleSheet("")

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                self.clear_layout(child.layout())

    def create_row_ui(self, layout, row_idx, label_text, code):
        safe_filename = code.replace('*', '_').replace('+', '_').replace('-', '_')
        expected_csv = f"{safe_filename}.csv"
        
        full_path = os.path.abspath(expected_csv)
        file_exists = os.path.exists(full_path)

        label = QLabel(label_text)
        
        code_lbl = QLabel(code)
        code_lbl.setProperty('class', 'code-label')
        code_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        
        btn_copy_code = QPushButton("Copy Code")
        btn_copy_code.clicked.connect(lambda ch, txt=code, b=btn_copy_code: self.copy_to_clipboard(txt, b))
        
        btn_copy_path = QPushButton("Copy Path")
        btn_copy_path.clicked.connect(lambda ch, txt=full_path, b=btn_copy_path: self.copy_to_clipboard(txt, b, "Path Copied!"))
        
        btn_plot = QPushButton("Plot")
        btn_plot.clicked.connect(lambda ch, path=full_path, title=code: self.plot_csv(path, title))

        status_indicator = QPushButton()
        status_indicator.setFixedSize(80, 28)
        status_indicator.setAttribute(Qt.WA_TransparentForMouseEvents) 
        status_indicator.setFocusPolicy(Qt.NoFocus)

        if file_exists:
            status_indicator.setText("Found")
            status_indicator.setStyleSheet("background-color: #a6e3a1; color: #11111b; font-weight: bold; border-radius: 3px;")
            btn_copy_path.setEnabled(True)
            
            btn_plot.setEnabled(True)
            btn_plot.setStyleSheet("background-color: #cba6f7; color: #11111b; font-weight: bold;") 
        else:
            status_indicator.setText("Missing")
            status_indicator.setStyleSheet("background-color: #f38ba8; color: #11111b; font-weight: bold; border-radius: 3px;")
            btn_copy_path.setEnabled(False)
            btn_plot.setEnabled(False)

        layout.addWidget(label, row_idx, 0)
        layout.addWidget(code_lbl, row_idx, 1)
        layout.addWidget(btn_copy_code, row_idx, 2)
        layout.addWidget(btn_copy_path, row_idx, 3)
        layout.addWidget(btn_plot, row_idx, 4)
        layout.addWidget(status_indicator, row_idx, 5)

    def generate_structures(self):
        self.clear_layout(self.col_flies)
        self.clear_layout(self.col_dflies)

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
                    label_text = f"{c1['name']} {gap}mo fly:"
                    code = f"{c1['code']}-2*{c2['code']}+{c3['code']}"
                    
                    self.create_row_ui(fly_layout, i, label_text, code)
                    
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
                    label_text = f"{c1['name']} {gap}mo dfly:"
                    code = f"{c1['code']}-3*{c2['code']}+3*{c3['code']}-{c4['code']}"
                    
                    self.create_row_ui(dfly_layout, i, label_text, code)
                    
                dfly_group.setLayout(dfly_layout)
                self.col_dflies.addWidget(dfly_group)

        self.col_flies.addStretch()
        self.col_dflies.addStretch()

    def plot_csv(self, file_path, title_code):
        try:
            df = pd.read_csv(file_path)
            if 'date' not in df.columns or len(df.columns) < 2:
                QMessageBox.warning(self, "Plot Error", "CSV is missing required 'date' or contract columns.")
                return

            # Round all numeric columns to 2 decimal places (Tick Size)
            numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns
            df[numeric_cols] = df[numeric_cols].round(2)

            # Extract the raw month digits from the CSV string (e.g. 'Jul 21')
            temp_dates = pd.to_datetime(df['date'], format='%b %d', errors='coerce')
            months = temp_dates.dt.month.tolist()

            # The anchor is the exact last valid row of the current (first) contract
            first_contract_col = df.columns[1]
            anchor_idx = df[first_contract_col].last_valid_index()
            
            # Fallback if the column is entirely empty for some reason
            if anchor_idx is None:
                anchor_idx = len(df) - 1

            # Target year inputted into the GUI is linked to that anchor point
            target_year = self.date_input.date().year()
            
            years = [0] * len(months)
            years[anchor_idx] = target_year

            # 1. Traverse backwards from the anchor to build historical years
            current_yr = target_year
            for i in range(anchor_idx - 1, -1, -1):
                if months[i] > months[i + 1]:
                    current_yr -= 1
                years[i] = current_yr

            # 2. Traverse forwards from the anchor to build future years
            current_yr = target_year
            for i in range(anchor_idx + 1, len(months)):
                if months[i] < months[i - 1]:
                    current_yr += 1
                years[i] = current_yr

            # 3. Re-combine the string with the dynamically injected chronological year
            clean_dates = []
            for d_str, y in zip(df['date'], years):
                # Safely handle the leap year bug
                if "Feb 29" in str(d_str) and not calendar.isleap(y):
                    d_str = str(d_str).replace("Feb 29", "Feb 28")
                
                clean_dates.append(f"{d_str} {y}")
            
            # Convert to actual Pandas Datetime sequence
            df['ChronologicalDate'] = pd.to_datetime(clean_dates, format='%b %d %Y')
            # 4. Create Interactive Plot
            fig = go.Figure()
            
            color_palette = [
                '#636EFA', '#EF553B', '#00CC96', '#AB63FA', '#FFA15A', 
                '#19D3F3', '#FF6692', '#B6E880', '#FF97FF', '#FECB52'
            ]
            
            col_index = 0
            for col in df.columns:
                if col not in ['date', 'ChronologicalDate']:
                    line_color = color_palette[col_index % len(color_palette)]
                    fig.add_trace(go.Scatter(
                        x=df['ChronologicalDate'], 
                        y=df[col], 
                        mode='lines', 
                        name=col,
                        line=dict(width=1.5, color=line_color),
                        connectgaps=True 
                    ))
                    col_index += 1

            fig.update_layout(
                title=f"Seasonality Timeline: {title_code}",
                xaxis_title="Date",
                yaxis_title="Spread Value",
                template="plotly_dark",
                hovermode="x unified",
                xaxis=dict(tickformat="%b %d"), 
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                margin=dict(l=40, r=40, t=80, b=40)
            )
            fig.show()

        except Exception as e:
            QMessageBox.critical(self, "Plotting Error", f"An error occurred while trying to plot:\n{str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = SmartSpreadScanner()
    window.show()
    sys.exit(app.exec_())