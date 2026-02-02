import streamlit as st
import sqlite3
import qrcode
import pandas as pd
import cv2
import numpy as np
import time
import os
import requests
import shutil
from io import BytesIO
from datetime import datetime
from PIL import Image

# --- CONFIGURATION ---
LINE_TOKEN = "ใส่_TOKEN_ของคุณตรงนี้" 
ADMIN_USER = "admin"
ADMIN_PWD = "1234" 
LATE_TIME = "08:30" 

# --- 1. Core Functions ---
def init_db():
    conn = sqlite3.connect('school_data.db', check_same_thread=False)
    c = conn.cursor()
    c.execute('CREATE TABLE IF NOT EXISTS students (student_id TEXT PRIMARY KEY, name TEXT, reg_date TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS attendance (student_id TEXT, name TEXT, date TEXT, time TEXT, status TEXT)')
    conn.commit()
    conn.close()
    if not os.path.exists('photos'): os.makedirs('photos')

def log_attendance(sid, name):
    conn = sqlite3.connect('school_data.db', check_same_thread=False)
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M:%S")
    status = "ตรงเวลา" if now.strftime("%H:%M") <= LATE_TIME else "สาย"
    conn.execute("INSERT INTO attendance VALUES (?, ?, ?, ?, ?)", (sid, name, date_str, time_str, status))
    conn.commit()
    conn.close()
    return status

def send_line_notify(message, student_id=None):
    if LINE_TOKEN == "ใส่_TOKEN_ของคุณตรงนี้": return
    url = "https://notify-api.line.me/api/notify"
    headers = {"Authorization": "Bearer " + LINE_TOKEN}
    data = {"message": message}
    files = None
    if student_id:
        img_path = f"photos/{student_id}.jpg"
        if os.path.exists(img_path):
            files = {"imageFile": open(img_path, "rb")}
    try: requests.post(url, headers=headers, data=data, files=files)
    except: pass

# --- 2. Custom CSS ---
def local_css():
    st.markdown("""
        <style>
        .main { background-color: #f0f2f6; }
        .stButton>button {
            border-radius: 10px; height: 3em; background-color: #00d1b2;
            color: white; border: none; transition: 0.3s; font-weight: bold; width: 100%;
        }
        .admin-card {
            background-color: white; padding: 20px; border-radius: 15px;
            box-shadow: 0 4px 10px rgba(0,0,0,0.05); border-left: 5px solid #00d1b2;
            margin-bottom: 20px;
        }
        .reset-box {
            background-color: #fff5f5; padding: 20px; border-radius: 15px;
            border: 2px dashed #ff4b4b; margin-top: 50px;
        }
        div[data-testid="stToast"] {
            background-color: #00d1b2 !important; color: white !important; font-size: 20px !important;
        }
        </style>
    """, unsafe_allow_html=True)

# --- 3. UI Setup ---
st.set_page_config(page_title="Attendance System Pro Max", layout="wide", page_icon="🛡️")
local_css()
init_db()

if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False

# --- SIDEBAR ---
with st.sidebar:
    st.title("🎓 School System")
    if not st.session_state['logged_in']:
        app_mode = "📸 หน้าเช็คชื่อ (นักเรียน)"
        user = st.text_input("Username")
        pwd = st.text_input("Password", type="password")
        if st.button("Login"):
            if user == ADMIN_USER and pwd == ADMIN_PWD:
                st.session_state['logged_in'] = True
                st.rerun()
            else: st.error("รหัสผ่านผิด")
    else:
        app_mode = st.radio("เมนู:", ["📸 หน้าเช็คชื่อ (นักเรียน)", "📊 รายงานและสถิติ", "🛡️ จัดการข้อมูลนักเรียน"])
        if st.button("Logout"):
            st.session_state['logged_in'] = False
            st.rerun()

# ==========================================
# 📸 หน้าเช็คชื่อ (รองรับทั้งคอมและไอแพด)
# ==========================================
if app_mode == "📸 หน้าเช็คชื่อ (นักเรียน)":
    st.markdown("<h1 style='text-align: center;'>📸 สแกน QR Code เข้าเรียน</h1>", unsafe_allow_html=True)
    
    # เพิ่มตัวเลือกโหมดกล้อง
    cam_choice = st.radio("เลือกรูปแบบการสแกน:", ["🎥 กล้องวิดีโอสด (สำหรับคอมพิวเตอร์)", "📱 กล้องถ่ายภาพ (สำหรับไอแพด/มือถือ)"], horizontal=True)
    
    col_cam, col_info = st.columns([2, 1])
    sid_to_process = None
    
    with col_cam:
        if cam_choice == "🎥 กล้องวิดีโอสด (สำหรับคอมพิวเตอร์)":
            if st.button("🚀 เปิดกล้องสแกน"):
                cap = cv2.VideoCapture(0)
                det = cv2.QRCodeDetector()
                last_id = ""
                while True:
                    ret, frame = cap.read()
                    if not ret: break
                    data, _, _ = det.detectAndDecode(frame)
                    if data and data.startswith("ID:"):
                        sid_found = data.replace("ID:", "")
                        if sid_found != last_id:
                            sid_to_process = sid_found # ส่ง ID ไปประมวลผลด้านล่าง
                            break 
                    cv2.imshow("Scanner (Press Q to exit)", frame)
                    if cv2.waitKey(1) & 0xFF == ord('q'): break
                cap.release()
                cv2.destroyAllWindows()
        
        else:
            # โหมดสำหรับไอแพด/มือถือ
            img_file = st.camera_input("ส่อง QR Code แล้วกดปุ่มถ่ายภาพ")
            if img_file:
                file_bytes = np.asarray(bytearray(img_file.read()), dtype=np.uint8)
                frame = cv2.imdecode(file_bytes, 1)
                det = cv2.QRCodeDetector()
                data, _, _ = det.detectAndDecode(frame)
                if data and data.startswith("ID:"):
                    sid_to_process = data.replace("ID:", "")
                else:
                    st.error("❌ ไม่พบ QR Code ในภาพ กรุณาลองใหม่")

    # --- ส่วนประมวลผลการเช็คชื่อ (ใช้ร่วมกันทั้ง 2 ระบบกล้อง) ---
    if sid_to_process:
        conn = sqlite3.connect('school_data.db', check_same_thread=False)
        res = conn.execute("SELECT name FROM students WHERE student_id=?", (sid_to_process,)).fetchone()
        conn.close()
        
        if res:
            name = res[0]
            att_status = log_attendance(sid_to_process, name)
            st.toast(f"✅ {name} ({att_status})", icon="🎓")
            send_line_notify(f"\n✅ เช็คชื่อเข้าเรียน\n👤 {name}\n⏰ {datetime.now().strftime('%H:%M')}", sid_to_process)
            
            with col_info:
                if os.path.exists(f"photos/{sid_to_process}.jpg"):
                    st.image(f"photos/{sid_to_process}.jpg", width=250)
                st.success(f"ชื่อ: {name}\nสถานะ: {att_status}")
        else:
            st.toast(f"❌ ไม่พบรหัส: {sid_to_process}", icon="⚠️")

# ==========================================
# 📊 รายงานและสถิติ (คงเดิม)
# ==========================================
elif app_mode == "📊 รายงานและสถิติ":
    st.markdown("<h1>📊 รายงานสถิติ</h1>", unsafe_allow_html=True)
    conn = sqlite3.connect('school_data.db')
    df_att = pd.read_sql_query("SELECT * FROM attendance", conn)
    conn.close()
    if not df_att.empty:
        m1, m2, m3 = st.columns(3)
        m1.metric("รวมการสแกน", len(df_att))
        m2.metric("ตรงเวลา", len(df_att[df_att['status'] == "ตรงเวลา"]))
        m3.metric("สาย", len(df_att[df_att['status'] == "สาย"]), delta_color="inverse")
        st.bar_chart(df_att['status'].value_counts())
        st.dataframe(df_att.sort_index(ascending=False), use_container_width=True)
    else:
        st.info("ไม่มีข้อมูลการเข้าเรียน")

# ==========================================
# 🛡️ จัดการข้อมูลนักเรียน + ปุ่ม RESET (คงเดิม)
# ==========================================
elif app_mode == "🛡️ จัดการข้อมูลนักเรียน":
    st.markdown("<h1>🛡️ จัดการข้อมูล</h1>", unsafe_allow_html=True)
    m_tab1, m_tab2, m_tab3 = st.tabs(["➕ เพิ่มนักเรียน", "📁 รายชื่อ/QR", "🧨 ล้างระบบทั้งหมด"])
    
    with m_tab1:
        with st.form("add_std", clear_on_submit=True):
            nid = st.text_input("รหัสนักเรียน (ID)")
            nname = st.text_input("ชื่อ-นามสกุล")
            uimg = st.file_uploader("อัปโหลดรูปภาพ", type=['jpg', 'png'])
            if st.form_submit_button("✅ บันทึกรายชื่อ"):
                if nid and nname and uimg:
                    try:
                        conn = sqlite3.connect('school_data.db')
                        conn.execute("INSERT INTO students VALUES (?,?,?)", (nid, nname, datetime.now().strftime("%Y-%m-%d")))
                        conn.commit(); conn.close()
                        Image.open(uimg).convert("RGB").save(f"photos/{nid}.jpg")
                        st.success(f"ลงทะเบียน {nname} เรียบร้อย")
                        st.rerun()
                    except: st.error("รหัส ID นี้มีในระบบแล้ว")

    with m_tab2:
        conn = sqlite3.connect('school_data.db')
        df = pd.read_sql_query("SELECT * FROM students", conn)
        conn.close()
        if df.empty: st.info("ยังไม่มีรายชื่อนักเรียน")
        for _, row in df.iterrows():
            with st.container():
                st.markdown("<div class='admin-card'>", unsafe_allow_html=True)
                c1, c2, c3 = st.columns([1,3,1])
                img_path = f"photos/{row['student_id']}.jpg"
                if os.path.exists(img_path): c1.image(img_path, width=80)
                c2.write(f"**ID:** {row['student_id']}  \n**ชื่อ:** {row['name']}")
                if c3.button("🗑️ ลบ", key=f"del_{row['student_id']}"):
                    conn = sqlite3.connect('school_data.db')
                    conn.execute("DELETE FROM students WHERE student_id=?", (row['student_id'],))
                    conn.commit(); conn.close()
                    if os.path.exists(img_path): os.remove(img_path)
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

    with m_tab3:
        st.markdown("<div class='reset-box'>", unsafe_allow_html=True)
        st.error("### 🧨 พื้นที่อันตราย: ล้างข้อมูลทั้งหมด")
        confirm_text = st.text_input("พิมพ์คำว่า **DELETE** เพื่อยืนยัน")
        if confirm_text == "DELETE":
            if st.button("🔥 ยืนยันการลบข้อมูลทั้งหมดในระบบ"):
                conn = sqlite3.connect('school_data.db')
                conn.execute("DELETE FROM students")
                conn.execute("DELETE FROM attendance")
                conn.commit(); conn.close()
                if os.path.exists('photos'):
                    shutil.rmtree('photos')
                    os.makedirs('photos')
                st.success("ล้างระบบเรียบร้อยแล้ว!")
                time.sleep(2)
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)