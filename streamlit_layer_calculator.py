import streamlit as st
import pandas as pd
from collections import defaultdict
from html.parser import HTMLParser
import io

# --- Core Logic (adapted from the original script) ---

class LayerHTMLParser(HTMLParser):
    """解析 LAYER.txt 的 HTML 表格"""
    def __init__(self):
        super().__init__()
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.current_row = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.in_table = True
        elif tag == 'tr' and self.in_table:
            self.in_row = True
            self.current_row = []
        elif tag == 'td' and self.in_row:
            self.in_cell = True

    def handle_endtag(self, tag):
        if tag == 'table':
            self.in_table = False
        elif tag == 'tr' and self.in_row:
            self.in_row = False
            if len(self.current_row) == 3:  # Net Name, Layer Name, Etch Length
                self.rows.append(self.current_row)
            self.current_row = []
        elif tag == 'td' and self.in_cell:
            self.in_cell = False

    def handle_data(self, data):
        if self.in_cell:
            self.current_row.append(data.strip())

def process_layer_data(html_content):
    """
    處理 LAYER.txt 的內容，計算 Etch Length 並返回 DataFrame。
    """
    parser = LayerHTMLParser()
    parser.feed(html_content)

    net_data = defaultdict(lambda: {
        'top_bottom': 0.0,
        'others': 0.0,
        'details': {}
    })

    # 處理每一行資料（跳過表頭）
    for row in parser.rows[1:] if len(parser.rows) > 1 else []:
        if len(row) >= 3:
            net_name = row[0].strip()
            layer_name = row[1].strip()
            try:
                etch_length = float(row[2].strip())
            except (ValueError, IndexError):
                continue

            if layer_name in net_data[net_name]['details']:
                net_data[net_name]['details'][layer_name] += etch_length
            else:
                net_data[net_name]['details'][layer_name] = etch_length

            if layer_name.upper() in ['TOP', 'BOTTOM']:
                net_data[net_name]['top_bottom'] += etch_length
            else:
                net_data[net_name]['others'] += etch_length

    # 轉換為 DataFrame
    output_rows = []
    for net_name in sorted(net_data.keys()):
        data = net_data[net_name]
        total = data['top_bottom'] + data['others']
        details = ', '.join([f"{layer}: {length:.2f}"
                            for layer, length in sorted(data['details'].items())])
        output_rows.append({
            'Net Name': net_name,
            'TOP+BOTTOM Etch Length (mils)': f"{data['top_bottom']:.2f}",
            'Other Layers Etch Length (mils)': f"{data['others']:.2f}",
            'Total Etch Length (mils)': f"{total:.2f}",
            'Layer Details': details
        })

    if not output_rows:
        return pd.DataFrame()

    return pd.DataFrame(output_rows)

# --- Streamlit UI ---

st.set_page_config(page_title="Layer Length Calculator", layout="wide")

st.title("Layer Length Calculator")
st.markdown("##### 寶蓓專用 -- 需要移除請付費")

st.sidebar.header("操作說明")
st.sidebar.info(
    "1. 點擊 'Browse files' 或拖曳 `LAYER.txt` 檔案到上傳區域。\n"
    "2. 點擊 '計算 Etch Length' 按鈕。\n"
    "3. 結果會顯示在主畫面上。\n"
    "4. 點擊 '下載 CSV' 按鈕即可儲存結果。"
)

# File Uploader
uploaded_file = st.file_uploader(
    "上傳 LAYER.txt 檔案",
    type=['txt'],
    help="請上傳從 Allegro 導出的 LAYER.txt 報表"
)

if 'result_df' not in st.session_state:
    st.session_state.result_df = None

if uploaded_file is not None:
    if st.button("計算 Etch Length", type="primary"):
        try:
            # To read file as string
            stringio = io.StringIO(uploaded_file.getvalue().decode("utf-8"))
            html_content = stringio.read()

            with st.spinner('正在解析與計算中...'):
                df = process_layer_data(html_content)

            if not df.empty:
                st.session_state.result_df = df
                st.success(f"成功處理 {len(df)} 個網路！")
            else:
                st.session_state.result_df = None
                st.warning("在檔案中找不到有效的 Net/Layer 資料。請確認檔案格式是否正確。" )

        except Exception as e:
            st.session_state.result_df = None
            st.error(f"處理過程中發生錯誤: {e}")
            st.error("請確認上傳的是正確的 LAYER.txt 檔案。" )

# Display results and download button
if st.session_state.result_df is not None:
    st.subheader("計算結果")
    st.dataframe(st.session_state.result_df)

    # Convert DataFrame to CSV string for download
    csv = st.session_state.result_df.to_csv(index=False).encode('utf-8-sig')

    st.download_button(
        label="下載 CSV 檔案",
        data=csv,
        file_name='layer_lengths.csv',
        mime='text/csv',
    )
else:
    st.info("請上傳檔案並點擊計算按鈕以顯示結果。" )
