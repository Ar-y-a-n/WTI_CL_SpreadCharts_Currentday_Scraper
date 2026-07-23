import sys
import os
import calendar
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QDateEdit, QSpinBox, 
                             QPushButton, QGroupBox, QGridLayout, 
                             QTableWidget, QTableWidgetItem, QHeaderView, QTabWidget)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor, QFont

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

class ZoomableTable(QTableWidget):
    """Custom table widget supporting Ctrl + Mouse Wheel zooming for dense data viewing."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.current_font_size = 10  
        self.setFont(QFont('Segoe UI', self.current_font_size))
        
    def wheelEvent(self, event):
        if event.modifiers() == Qt.ControlModifier:
            if event.angleDelta().y() > 0:
                self.current_font_size = min(24, self.current_font_size + 1)
            else:
                self.current_font_size = max(6, self.current_font_size - 1)
            
            font = self.font()
            font.setPointSize(self.current_font_size)
            self.setFont(font)
            self.resizeColumnsToContents()
            self.verticalHeader().setDefaultSectionSize(self.current_font_size + 14)
            event.accept()
        else:
            super().wheelEvent(event)


class SmartSpreadPortal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Spread Analytical Portal - Multi Tab Edition")
        self.resize(1600, 900)
        
        self.setStyleSheet("""
            QWidget { background-color: #1e1e2e; color: #cdd6f4; font-family: 'Segoe UI'; font-size: 13px; }
            QGroupBox { font-weight: bold; border: 1px solid #45475a; border-radius: 5px; margin-top: 10px; padding-top: 15px; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 3px; color: #89b4fa; }
            QSpinBox, QDateEdit { background-color: #181825; border: 1px solid #313244; border-radius: 3px; padding: 4px; color: #a6e3a1; }
            QPushButton { background-color: #89b4fa; color: #11111b; border: none; border-radius: 3px; padding: 6px 14px; font-weight: bold; }
            QPushButton:hover { background-color: #b4befe; }
            QPushButton:pressed { background-color: #74c7ec; }
            QTabWidget::pane { border: 1px solid #313244; background: #1e1e2e; }
            QTabBar::tab { background: #181825; color: #a6adc8; border: 1px solid #313244; padding: 8px 16px; border-top-left-radius: 4px; border-top-right-radius: 4px; }
            QTabBar::tab:selected { background: #313244; color: #89b4fa; font-weight: bold; }
            QTableWidget { background-color: #000000; border: 1px solid #313244; gridline-color: #2b2b2b; color: #ffffff; }
            QTableWidget::item { background-color: #000000; } 
            QHeaderView::section { background-color: #11111b; padding: 4px; border: 1px solid #2b2b2b; font-weight: bold; color: #89b4fa; font-size: 11px; }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # --- Top Settings Panel ---
        settings_group = QGroupBox("Configuration")
        settings_layout = QVBoxLayout()
        
        date_layout = QHBoxLayout()
        date_layout.addWidget(QLabel("Current Date (Target Anchor):"))
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate.currentDate()) 
        date_layout.addWidget(self.date_input)
        
        zoom_hint = QLabel("💡 <i>Hold Ctrl + Scroll to zoom in/out. Click Headers to sort (Asc -> Desc -> Orig)</i>")
        zoom_hint.setStyleSheet("color: #a6adc8; font-size: 12px;")
        date_layout.addStretch()
        date_layout.addWidget(zoom_hint)
        
        grid_layout = QGridLayout()
        grid_layout.addWidget(QLabel("Structure Length"), 0, 0)
        grid_layout.addWidget(QLabel("Flies Count"), 0, 1)
        grid_layout.addWidget(QLabel("D-Flies Count"), 0, 2)
        
        self.spins_fly = {}
        self.spins_dfly = {}
        self.intervals = [(1, "1-Month", 20), (3, "3-Month", 12), (6, "6-Month", 9), (12, "12-Month", 6)]
        
        for row, (interval, name, default_val) in enumerate(self.intervals, start=1):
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
        
        self.btn_generate = QPushButton("Generate & Scan CSV Data")
        self.btn_generate.setStyleSheet("background-color: #a6e3a1; color: #11111b; padding: 8px;")
        self.btn_generate.clicked.connect(self.generate_and_scan)
        settings_layout.addWidget(self.btn_generate)
        
        settings_group.setLayout(settings_layout)
        main_layout.addWidget(settings_group)

        # --- Data Stores ---
        self.data_store = {'flies': [], 'dflies': []}
        self.sort_states = {} # tracks table sorts: id(table) -> {col_idx: state(0,1,2)}

        # --- Dashboard UI Hierarchy (Tabs) ---
        self.main_tabs = QTabWidget()
        main_layout.addWidget(self.main_tabs)

        self.tab_flies = QTabWidget()
        self.tab_dflies = QTabWidget()
        self.main_tabs.addTab(self.tab_flies, "Flies")
        self.main_tabs.addTab(self.tab_dflies, "D-Flies")

        # Create sub-tables matching the requested 4 views
        self.tables = {}
        for parent_tab, group_name in [(self.tab_flies, 'flies'), (self.tab_dflies, 'dflies')]:
            self.tables[group_name] = {
                'ol': ZoomableTable(),
                'nool': ZoomableTable(),
                'rv': ZoomableTable(),
                'drift': ZoomableTable()
            }
            parent_tab.addTab(self.tables[group_name]['ol'], "OL")
            parent_tab.addTab(self.tables[group_name]['nool'], "No-OL")
            parent_tab.addTab(self.tables[group_name]['rv'], "RV")
            parent_tab.addTab(self.tables[group_name]['drift'], "Drifts")

            self.setup_table(self.tables[group_name]['ol'], 'ol')
            self.setup_table(self.tables[group_name]['nool'], 'nool')
            self.setup_table(self.tables[group_name]['rv'], 'rv')
            self.setup_table(self.tables[group_name]['drift'], 'drift')

    def setup_table(self, table, tab_type):
        if tab_type == 'ol':
            cols = ["Contract Structure", "Status", "12m RV", "12m P/F RV", "6m Past RV", "6m Past (Self) RV", "Curr Date RV", 
                    "1m Drift", "3m Drift", "6m Drift", "12m Drift", "24m Drift", "36m Drift", "60m Drift"]
        elif tab_type == 'nool':
            cols = ["Contract Structure", "Status", "12m RV (No-OL)", "12m P/F RV (No-OL)", "6m Past RV (No-OL)", "6m Past (Self) RV (No-OL)", "Curr Date RV (No-OL)", 
                    "1m Drift (No-OL)", "3m Drift (No-OL)", "6m Drift (No-OL)", "12m Drift (No-OL)", "24m Drift (No-OL)", "36m Drift (No-OL)", "60m Drift (No-OL)"]
        elif tab_type == 'rv':
            cols = ["Contract Structure", "Status", "12m RV", "12m RV (No-OL)", "12m P/F RV", "12m P/F RV (No-OL)", 
                    "6m Past RV", "6m Past RV (No-OL)", "6m Past (Self) RV", "6m Past (Self) RV (No-OL)", "Curr Date RV", "Curr Date RV (No-OL)"]
        elif tab_type == 'drift':
            cols = ["Contract Structure", "Status", "1m Drift", "1m Drift (No-OL)", "3m Drift", "3m Drift (No-OL)", "6m Drift", "6m Drift (No-OL)", 
                    "12m Drift", "12m Drift (No-OL)", "24m Drift", "24m Drift (No-OL)", "36m Drift", "36m Drift (No-OL)", "60m Drift", "60m Drift (No-OL)"]

        table.setColumnCount(len(cols))
        table.setHorizontalHeaderLabels(cols)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(24)
        
        # Connect sort logic
        self.sort_states[id(table)] = {i: 0 for i in range(len(cols))}
        table.horizontalHeader().sectionClicked.connect(lambda col, t=table, t_type=tab_type: self.handle_sort(t, t_type, col))

    def handle_sort(self, table, tab_type, col_idx):
        # 0: Orig, 1: Asc, 2: Desc
        current_state = self.sort_states[id(table)].get(col_idx, 0)
        new_state = (current_state + 1) % 3
        
        # Reset all other cols
        for i in range(table.columnCount()):
            self.sort_states[id(table)][i] = 0
        self.sort_states[id(table)][col_idx] = new_state
        
        group_name = 'flies' if table in self.tables['flies'].values() else 'dflies'
        self.render_table(group_name, tab_type)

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
                name = f"{MONTH_NAMES[check_m]} {y_str}"
                contracts.append({"code": code, "name": name})
            check_m += 1
            if check_m > 12:
                check_m = 1
                check_y += 1
        return contracts

    def generate_and_scan(self):
        target_qdate = self.date_input.date()
        self.data_store = {'flies': [], 'dflies': []}

        intervals = [1, 3, 6, 12]
        
        # Build Data for Flies
        for gap in intervals:
            fly_count = self.spins_fly[gap].value()
            if fly_count > 0:
                cat_name = f"{gap}-Month Flies"
                cat_data = {'category': cat_name, 'items': []}
                allowed = ALLOWED_MONTHS[gap]
                contracts_fly = self.get_filtered_contracts(target_qdate, allowed, fly_count + 2)
                for i in range(fly_count):
                    c1, c2, c3 = contracts_fly[i], contracts_fly[i+1], contracts_fly[i+2]
                    code = f"{c1['code']}-2*{c2['code']}+{c3['code']}"
                    readable_name = f"{c1['name']} {gap}mo Fly"
                    cat_data['items'].append(self.process_contract(code, readable_name, target_qdate))
                self.data_store['flies'].append(cat_data)

        # Build Data for D-Flies
        for gap in intervals:
            dfly_count = self.spins_dfly[gap].value()
            if dfly_count > 0:
                cat_name = f"{gap}-Month D-Flies"
                cat_data = {'category': cat_name, 'items': []}
                allowed = ALLOWED_MONTHS[gap]
                contracts_dfly = self.get_filtered_contracts(target_qdate, allowed, dfly_count + 3)
                for i in range(dfly_count):
                    c1, c2, c3, c4 = contracts_dfly[i], contracts_dfly[i+1], contracts_dfly[i+2], contracts_dfly[i+3]
                    code = f"{c1['code']}-3*{c2['code']}+3*{c3['code']}-{c4['code']}"
                    readable_name = f"{c1['name']} {gap}mo D-Fly"
                    cat_data['items'].append(self.process_contract(code, readable_name, target_qdate))
                self.data_store['dflies'].append(cat_data)

        # Render all tables initially
        for grp in ['flies', 'dflies']:
            for t_type in ['ol', 'nool', 'rv', 'drift']:
                self.render_table(grp, t_type)

    def process_contract(self, code, display_name, target_qdate):
        safe_filename = code.replace('*', '_').replace('+', '_').replace('-', '_') + ".csv"
        full_path = os.path.abspath(safe_filename)
        
        item_data = {'code': code, 'name': display_name, 'status': "Missing CSV", 'metrics': {}}
        if os.path.exists(full_path):
            item_data['status'] = "Processed"
            item_data['metrics'] = self.calculate_metrics(full_path, target_qdate)
        return item_data

    def get_metric_mapping(self, tab_type):
        if tab_type == 'ol':
            return ['rv_12', 'rv_12_pf', 'rv_6m_past', 'rv_6m_past_self', 'rv_curr', 
                    'drift_1', 'drift_3', 'drift_6', 'drift_12', 'drift_24', 'drift_36', 'drift_60']
        elif tab_type == 'nool':
            return ['rv_12_nool', 'rv_12_pf_nool', 'rv_6m_past_nool', 'rv_6m_past_self_nool', 'rv_curr_nool', 
                    'drift_1_nool', 'drift_3_nool', 'drift_6_nool', 'drift_12_nool', 'drift_24_nool', 'drift_36_nool', 'drift_60_nool']
        elif tab_type == 'rv':
            return ['rv_12', 'rv_12_nool', 'rv_12_pf', 'rv_12_pf_nool', 'rv_6m_past', 'rv_6m_past_nool', 
                    'rv_6m_past_self', 'rv_6m_past_self_nool', 'rv_curr', 'rv_curr_nool']
        elif tab_type == 'drift':
            return ['drift_1', 'drift_1_nool', 'drift_3', 'drift_3_nool', 'drift_6', 'drift_6_nool', 
                    'drift_12', 'drift_12_nool', 'drift_24', 'drift_24_nool', 'drift_36', 'drift_36_nool', 'drift_60', 'drift_60_nool']

    def render_table(self, group_name, tab_type):
        table = self.tables[group_name][tab_type]
        data = self.data_store[group_name]
        
        metric_keys = self.get_metric_mapping(tab_type)
        
        # Identify sort params
        sort_col_idx = -1
        sort_state = 0
        for col, state in self.sort_states[id(table)].items():
            if state != 0:
                sort_col_idx = col
                sort_state = state
                break
                
        table.setRowCount(0)
        
        # Clone data so we can sort without ruining original structure
        import copy
        display_data = copy.deepcopy(data)
        
        def safe_float(v):
            return float(v) if v is not None and not pd.isna(v) else float('-inf' if sort_state == 2 else 'inf')

        # Sort logic (sorts within categories)
        if sort_state != 0:
            for section in display_data:
                if sort_col_idx == 0:
                    section['items'].sort(key=lambda x: x['name'], reverse=(sort_state==2))
                elif sort_col_idx == 1:
                    section['items'].sort(key=lambda x: x['status'], reverse=(sort_state==2))
                else:
                    m_idx = sort_col_idx - 2
                    m_key = metric_keys[m_idx]
                    section['items'].sort(key=lambda x: safe_float(x['metrics'].get(m_key)), reverse=(sort_state==2))

        for section in display_data:
            # Section Header (Left aligned, visually distinct)
            row_idx = table.rowCount()
            table.insertRow(row_idx)
            hdr_item = QTableWidgetItem(section['category'])
            hdr_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            hdr_item.setBackground(QColor("#313244"))
            hdr_item.setForeground(QColor("#89b4fa"))
            font = hdr_item.font()
            font.setBold(True)
            hdr_item.setFont(font)
            table.setItem(row_idx, 0, hdr_item)
            table.setSpan(row_idx, 0, 1, table.columnCount())
            hdr_item.setFlags(Qt.ItemIsEnabled)
            
            # Data Rows
            for item in section['items']:
                row_idx = table.rowCount()
                table.insertRow(row_idx)
                
                name_item = QTableWidgetItem(item['name'])
                name_item.setToolTip(item['code'])
                name_item.setForeground(QColor("#89b4fa"))
                table.setItem(row_idx, 0, name_item)
                
                status_item = QTableWidgetItem(item['status'])
                status_item.setForeground(QColor("#ffffff" if item['status'] == "Processed" else "#f38ba8"))
                table.setItem(row_idx, 1, status_item)
                
                for idx, m_key in enumerate(metric_keys):
                    val = item['metrics'].get(m_key)
                    col_idx = idx + 2
                    
                    if val is None or pd.isna(val) or item['status'] != "Processed":
                        dash_item = QTableWidgetItem("-")
                        dash_item.setForeground(QColor("#ffffff"))
                        dash_item.setTextAlignment(Qt.AlignCenter)
                        table.setItem(row_idx, col_idx, dash_item)
                    else:
                        v_item = QTableWidgetItem(f"{val:.2f}")
                        v_item.setTextAlignment(Qt.AlignCenter)
                        
                        # Dynamically apply color formatting based on the metric name
                        color = "#ffffff"
                        if 'rv' in m_key:
                            if val > 70: color = "#f38ba8"
                            elif val < 30: color = "#a6e3a1"
                        elif 'drift' in m_key:
                            if val > 0: color = "#a6e3a1"
                            elif val < 0: color = "#f38ba8"
                            
                        v_item.setForeground(QColor(color))
                        table.setItem(row_idx, col_idx, v_item)

        table.resizeColumnsToContents()

    def drop_min_max_cols(self, df_subset, cols_to_check):
        """Drops entire column (contract year) that holds absolute min or max."""
        if df_subset.empty or len(cols_to_check) <= 2: return cols_to_check
        s = df_subset[cols_to_check].stack()
        if s.empty: return cols_to_check
        mi_col = s.idxmin()[1]
        ma_col = s.idxmax()[1]
        return [c for c in cols_to_check if c not in (mi_col, ma_col)]

    def drop_min_max_1d(self, series):
        """Drops single min and max points for a 1D slice (like curr_date)."""
        s = series.dropna()
        if len(s) <= 2: return s.index.tolist()
        return s.drop([s.idxmin(), s.idxmax()]).index.tolist()

    def calculate_metrics(self, file_path, target_qdate):
        res = {}
        try:
            df = pd.read_csv(file_path)
            if 'date' not in df.columns or len(df.columns) < 2: return res
            
            target_year = target_qdate.year()
            target_dt = pd.to_datetime(target_qdate.toString(Qt.ISODate))
            
            temp_dates = pd.to_datetime(df['date'], format='%b %d', errors='coerce')
            months = temp_dates.dt.month.tolist()
            first_contract_col = df.columns[1]
            anchor_idx = df[first_contract_col].last_valid_index()
            if anchor_idx is None: anchor_idx = len(df) - 1
            
            years = [0] * len(months)
            years[anchor_idx] = target_year
            
            curr_yr = target_year
            for i in range(anchor_idx - 1, -1, -1):
                if months[i] > months[i + 1]: curr_yr -= 1
                years[i] = curr_yr
            curr_yr = target_year
            for i in range(anchor_idx + 1, len(months)):
                if months[i] < months[i - 1]: curr_yr += 1
                years[i] = curr_yr
                
            clean_dates = []
            for d_str, y in zip(df['date'], years):
                if "Feb 29" in str(d_str) and not calendar.isleap(y):
                    d_str = str(d_str).replace("Feb 29", "Feb 28")
                clean_dates.append(f"{d_str} {y}")
                
            df['ChronologicalDate'] = pd.to_datetime(clean_dates, format='%b %d %Y')
            df.set_index('ChronologicalDate', inplace=True)
            df.drop(columns=['date'], inplace=True)
            
            numeric_cols = df.select_dtypes(include=['float64', 'int64']).columns
            df[numeric_cols] = df[numeric_cols].round(2)
            
            col_curr = numeric_cols[0]
            cols_hist = list(numeric_cols[1:])
            
            if target_dt not in df.index:
                valid_dates = df.index[df.index <= target_dt]
                if valid_dates.empty: return res
                target_dt = valid_dates.max()
                
            val0 = df.loc[target_dt, col_curr]
            if pd.isna(val0): return res
            
            def calc_rv(v, series):
                s = series.dropna()
                if s.empty: return None
                mi, ma = s.min(), s.max()
                if mi == ma: return 50.0
                return (v - mi) / (ma - mi) * 100

            dt_m6 = target_dt - pd.DateOffset(months=6)
            dt_p6 = target_dt + pd.DateOffset(months=6)

            # 1. 12m RV
            mask_12m = (df.index >= dt_m6) & (df.index <= dt_p6)
            df_12m = df.loc[mask_12m, cols_hist]
            res['rv_12'] = calc_rv(val0, df_12m.stack())
            cols_12m_nool = self.drop_min_max_cols(df_12m, cols_hist)
            res['rv_12_nool'] = calc_rv(val0, df.loc[mask_12m, cols_12m_nool].stack())

            # 2. 12m P/F RV (Past 6m Self + Next 6m Hist)
            mask_past6 = (df.index >= dt_m6) & (df.index <= target_dt)
            mask_fut6 = (df.index > target_dt) & (df.index <= dt_p6)
            
            s_self = df.loc[mask_past6, col_curr]
            df_hist_fut = df.loc[mask_fut6, cols_hist]
            
            pf_stack = pd.concat([s_self.dropna(), df_hist_fut.stack()])
            res['rv_12_pf'] = calc_rv(val0, pf_stack)
            
            cols_fut_nool = self.drop_min_max_cols(df_hist_fut, cols_hist)
            pf_stack_nool = pd.concat([s_self.dropna(), df.loc[mask_fut6, cols_fut_nool].stack()])
            res['rv_12_pf_nool'] = calc_rv(val0, pf_stack_nool)

            # 3. 6m Past RV (Historical only)
            df_hist_past = df.loc[mask_past6, cols_hist]
            res['rv_6m_past'] = calc_rv(val0, df_hist_past.stack())
            cols_past_nool = self.drop_min_max_cols(df_hist_past, cols_hist)
            res['rv_6m_past_nool'] = calc_rv(val0, df.loc[mask_past6, cols_past_nool].stack())

            # 4. 6m Past RV (With Self)
            past_self_stack = pd.concat([df_hist_past.stack(), s_self.dropna()])
            res['rv_6m_past_self'] = calc_rv(val0, past_self_stack)
            past_self_stack_nool = pd.concat([df.loc[mask_past6, cols_past_nool].stack(), s_self.dropna()])
            res['rv_6m_past_self_nool'] = calc_rv(val0, past_self_stack_nool)

            # 5. Curr Date RV
            if target_dt in df.index:
                s_curr = df.loc[target_dt, cols_hist]
                res['rv_curr'] = calc_rv(val0, s_curr)
                idx_nool = self.drop_min_max_1d(s_curr)
                res['rv_curr_nool'] = calc_rv(val0, s_curr.loc[idx_nool])

            # Drift Calculations
            t0_hist = df.loc[target_dt, cols_hist]
            for m in [1, 3, 6, 12, 24, 36, 60]:
                h_dt = target_dt + pd.DateOffset(months=m)
                valid_h = df.index[df.index <= h_dt]
                if valid_h.empty: continue
                closest_h = valid_h.max()
                if (h_dt - closest_h).days > 15: continue
                
                h_hist = df.loc[closest_h, cols_hist]
                deltas = (h_hist - t0_hist).dropna()
                
                if len(deltas) > 0:
                    res[f'drift_{m}'] = deltas.mean() / m
                    
                    if len(deltas) > 2:
                        # Find contract columns giving max/min drift and drop them
                        min_col, max_col = deltas.idxmin(), deltas.idxmax()
                        deltas_nool = deltas.drop([min_col, max_col])
                        res[f'drift_{m}_nool'] = deltas_nool.mean() / m
                    else:
                        res[f'drift_{m}_nool'] = res[f'drift_{m}']

        except Exception as e:
            print(f"Error calculating {file_path}: {e}")
            
        return res

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = SmartSpreadPortal()
    window.show()
    sys.exit(app.exec_())