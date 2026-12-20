# -*- coding: utf-8 -*-
from flask import Flask, render_template_string, request, session, Response, jsonify
from flask_cors import CORS
import pyautogui
import pyperclip
import io
from PIL import Image
import waitress
import threading
import socket
import tkinter as tk
from tkinter import messagebox, simpledialog
import os
import sys
import json
import time
import hmac
import subprocess
import mss

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = False

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mobile.pc.ctrl.2026")

app = Flask(__name__)
CORS(app, supports_credentials=True, allow_headers=["Content-Type", "X-PWD"])
app.secret_key = "mobile_pc_ctrl_20260723"

server_running = False
PORT = 5000
access_password = ""
web_thread = None
waitress_server = None
screen_lock = threading.Lock()
drag_lock = threading.Lock()
mouse_lock = threading.Lock()
focus_state = {"editing": False}
focus_lock = threading.Lock()

_sct = mss.mss()
_monitor = _sct.monitors[1]


# ===================== 窗口图标 =====================
def get_resource_path(rel_path):
    try:
        base = sys._MEIPASS
    except Exception:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, rel_path)


def set_window_icon(root):
    try:
        root.iconbitmap(get_resource_path("icon.ico"))
    except Exception:
        pass


# ===================== 焦点检测 =====================
EDIT_CLASSNAMES = {
    "Edit", "RichEdit", "RichEdit20A", "RichEdit20W", "RichEdit50W",
    "TEdit", "TMemo", "TComboBox", "TListBox",
}


def get_focus_editing():
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False
        thread_id = user32.GetWindowThreadProcessId(hwnd, None)

        class GUITHREADINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("flags", wintypes.DWORD),
                ("hwndActive", wintypes.HWND),
                ("hwndFocus", wintypes.HWND),
                ("hwndCapture", wintypes.HWND),
                ("hwndMenuOwner", wintypes.HWND),
                ("hwndMoveSize", wintypes.HWND),
                ("hwndCaret", wintypes.HWND),
                ("rcCaret", wintypes.RECT),
            ]

        gti = GUITHREADINFO()
        gti.cbSize = ctypes.sizeof(GUITHREADINFO)
        if not user32.GetGUIThreadInfo(thread_id, ctypes.byref(gti)):
            return False
        focus_hwnd = gti.hwndFocus
        if not focus_hwnd:
            return bool(gti.hwndCaret)

        fc = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(focus_hwnd, fc, 256)
        focus_class = fc.value

        if focus_class in EDIT_CLASSNAMES:
            return True
        if focus_class.startswith("Edit") or focus_class.startswith("RichEdit"):
            return True
        if focus_class.startswith("Chrome_") and gti.hwndCaret:
            return True
        if focus_class.startswith("Mozilla") and gti.hwndCaret:
            return True
        if focus_class.startswith("ApplicationFrame") and gti.hwndCaret:
            return True
        return False
    except Exception:
        return False


def focus_watcher():
    global focus_state
    last = False
    while server_running:
        try:
            cur = get_focus_editing()
            if cur != last:
                with focus_lock:
                    focus_state["editing"] = cur
                last = cur
        except Exception:
            pass
        time.sleep(0.3)


# ===================== 登录页 =====================
HTML_LOGIN = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>访问验证</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;}
body{
    background:linear-gradient(135deg,#eef2f7,#dbe4ee,#cfd9e6);
    min-height:100vh;display:flex;justify-content:center;align-items:center;
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
}
.login-box{
    background:rgba(255,255,255,0.85);backdrop-filter:blur(20px);
    border:1px solid rgba(0,0,0,0.06);border-radius:24px;
    padding:48px 36px;width:380px;max-width:92%;
    box-shadow:0 25px 60px rgba(30,50,80,0.15);
}
h2{color:#1f2937;text-align:center;font-weight:600;font-size:22px;letter-spacing:2px;margin-bottom:8px;}
.subtitle{color:#8b95a5;text-align:center;font-size:13px;margin-bottom:32px;letter-spacing:1px;}
.lock-icon{text-align:center;font-size:48px;margin-bottom:16px;}
.input-group{position:relative;margin-bottom:24px;}
.input-group input{
    width:100%;padding:16px 18px;font-size:16px;
    background:#f6f8fb;border:1px solid #dde3ec;border-radius:12px;
    color:#1f2937;outline:none;transition:all 0.3s;letter-spacing:1px;
}
.input-group input:focus{border-color:#007aff;background:#fff;box-shadow:0 0 0 4px rgba(0,122,255,0.1);}
.input-group input::placeholder{color:#a8b2c1;}
.login-btn{
    width:100%;padding:16px;font-size:17px;font-weight:600;
    background:linear-gradient(135deg,#007aff,#0062cc);color:#fff;
    border:none;border-radius:12px;cursor:pointer;transition:all 0.3s;letter-spacing:1px;
}
.login-btn:hover{transform:translateY(-2px);box-shadow:0 10px 30px rgba(0,122,255,0.25);}
.login-btn:active{transform:scale(0.98);}
.error-msg{color:#e5484d;text-align:center;font-size:13px;margin-top:16px;min-height:20px;}
</style>
</head>
<body>
<div class="login-box">
    <div class="lock-icon">🔐</div>
    <h2>安全验证</h2>
    <p class="subtitle">请输入密码以继续</p>
    <div class="input-group">
        <input type="password" id="pwdInput" placeholder="请输入密码..." autofocus>
    </div>
    <button class="login-btn" onclick="submitPwd()">确认访问</button>
    <div class="error-msg" id="errorMsg"></div>
</div>
<script>
document.getElementById("pwdInput").addEventListener("keydown",e=>{if(e.key==="Enter")submitPwd();});
function submitPwd(){
    let val = document.getElementById("pwdInput").value;
    if(!val.trim()){document.getElementById("errorMsg").textContent="请输入密码";return;}
    fetch("/checkpwd",{
        method:"POST",
        headers:{"Content-Type":"application/x-www-form-urlencoded"},
        body:"pwd="+encodeURIComponent(val)
    }).then(r=>r.json()).then(d=>{
        if(d.ok){
            const next = new URLSearchParams(location.search).get("next") || "/";
            location.href = next;
        }else{
            document.getElementById("errorMsg").textContent="❌ 密码错误，请重试";
            document.getElementById("pwdInput").value="";
            document.getElementById("pwdInput").focus();
        }
    }).catch(()=>{document.getElementById("errorMsg").textContent="⚠️ 网络连接失败";});
}
</script>
</body>
</html>
"""

HTML_MOBILE_CTRL = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<title>RemoteLink</title>
<style>
*{margin:0;padding:0;box-sizing:border-box;}
body{background:linear-gradient(160deg,#f2f6fb,#e4ecf5);min-height:100vh;
    display:flex;justify-content:center;align-items:center;
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;}
.container{width:100%;max-width:400px;padding:24px 20px 36px;}
.header{text-align:center;margin-bottom:32px;}
.header h1{color:#1f2937;font-size:26px;font-weight:700;letter-spacing:1px;}
.header .sub{color:#8b95a5;font-size:12px;margin-top:6px;letter-spacing:2px;}
.mode-badge{display:inline-block;background:rgba(0,122,255,0.1);color:#007aff;font-size:11px;
    padding:4px 16px;border-radius:20px;margin-top:8px;letter-spacing:1px;border:1px solid rgba(0,122,255,0.18);}
.main-btn{display:flex;align-items:center;justify-content:center;width:100%;padding:22px;
    font-size:20px;font-weight:600;border:none;border-radius:16px;cursor:pointer;
    transition:all 0.3s;color:#fff;gap:12px;}
.main-btn .btn-icon{font-size:28px;}
.main-btn-screen{background:linear-gradient(135deg,#007aff,#0062cc);box-shadow:0 8px 30px rgba(0,122,255,0.3);}
.main-btn-screen:active{transform:scale(0.97);}
.features{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:24px;}
.feature-item{background:#fff;border:1px solid #e3e9f1;border-radius:12px;padding:16px 12px;
    text-align:center;color:#6b7686;font-size:12px;box-shadow:0 2px 8px rgba(30,50,80,0.04);}
.feature-item .fi-icon{font-size:22px;display:block;margin-bottom:6px;}
.status-bar{margin-top:28px;padding:16px;background:#fff;border:1px solid #e3e9f1;border-radius:12px;
    text-align:center;color:#8b95a5;font-size:11px;letter-spacing:0.5px;box-shadow:0 2px 8px rgba(30,50,80,0.04);}
.status-bar .dot{display:inline-block;width:6px;height:6px;background:#2ecc71;border-radius:50%;
    margin-right:6px;animation:pulse 2s infinite;}
@keyframes pulse{0%,100%{opacity:1;}50%{opacity:0.3;}}
</style>
</head>
<body>
<div class="container">
    <div class="header">
        <h1>RemoteLink</h1>
        <div class="sub">Windows · 实时屏幕</div>
        <div class="mode-badge">🏠 内网模式</div>
    </div>
    <button class="main-btn main-btn-screen" onclick="openScreen()">
        <span class="btn-icon">📱</span> 控制屏幕
    </button>
    <div class="features">
        <div class="feature-item"><span class="fi-icon">👆</span>单击/双击左键</div>
        <div class="feature-item"><span class="fi-icon">✊</span>长按右键</div>
        <div class="feature-item"><span class="fi-icon">↕️</span>双指滚动</div>
        <div class="feature-item"><span class="fi-icon">⌨️</span>文字输入</div>
    </div>
    <div class="status-bar"><span class="dot"></span> 已连接 · 实时控制</div>
</div>
<script>
function openScreen(){
    window.open(window.location.origin + "/screenview","_blank");
}
</script>
</body>
</html>
"""

HTML_SCREEN = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,user-scalable=no,maximum-scale=1,viewport-fit=cover">
<title>RemoteLink</title>
<style>
*{margin:0;padding:0;}
html,body{width:100%;height:100%;background:#eef2f7;overflow:hidden;}
body{width:100vw;height:100vh;height:100dvh;}
#stage{position:relative;width:100vw;height:calc(100vh - 34px);height:calc(100dvh - 34px);
    display:flex;align-items:center;justify-content:center;overflow:hidden;}
#imgWrap{position:relative;line-height:0;touch-action:none;}
#stream{width:100%;height:100%;display:block;touch-action:none !important;
    -webkit-touch-callout:none !important;-webkit-user-select:none !important;user-select:none !important;}
#cursor{position:absolute;left:0;top:0;width:22px;height:22px;pointer-events:none;
    transform:translate(-2px,-2px);filter:drop-shadow(0 1px 2px rgba(0,0,0,0.35));
    transition:left 0.06s linear, top 0.06s linear;z-index:50;}
#cursor svg{width:100%;height:100%;display:block;}
#bottomBar{position:fixed;left:0;right:0;bottom:0;height:34px;background:rgba(255,255,255,0.94);
    border-top:1px solid rgba(0,0,0,0.06);backdrop-filter:blur(12px);
    display:flex;align-items:center;justify-content:space-between;padding:0 6px;gap:2px;
    z-index:9998;box-shadow:0 -2px 12px rgba(30,50,80,0.08);box-sizing:border-box;}
.barBtn{width:30px;height:28px;border:none;border-radius:6px;background:transparent;
    color:#007aff;font-size:16px;cursor:pointer;display:flex;align-items:center;justify-content:center;
    transition:background 0.15s, transform 0.1s;}
.barBtn:active{transform:scale(0.9);background:rgba(0,122,255,0.1);}
#kbBtn.hint{background:rgba(0,122,255,0.18);animation:kbPulse 1s infinite;}
@keyframes kbPulse{0%,100%{background:rgba(0,122,255,0.12);}50%{background:rgba(0,122,255,0.28);}}
#inputModal{position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(30,40,60,0.35);
    z-index:10000;display:none;align-items:center;justify-content:center;}
#inputBoxWrap{background:#fff;padding:20px;width:92%;max-width:440px;border-radius:16px;
    box-shadow:0 20px 60px rgba(30,50,80,0.25);border:1px solid #e3e9f1;}
#inputRow{display:flex;gap:8px;align-items:center;margin-bottom:14px;}
#textInput{flex:1;box-sizing:border-box;font-size:18px;padding:14px 16px;
    border:1px solid #dde3ec;border-radius:10px;background:#f6f8fb;color:#1f2937;outline:none;}
#textInput:focus{border-color:#007aff;background:#fff;}
#textInput::placeholder{color:#a8b2c1;}
#backspaceBtn{width:48px;height:48px;flex:0 0 48px;border:none;border-radius:10px;
    background:#eef2f7;color:#007aff;font-size:22px;font-weight:600;cursor:pointer;}
#backspaceBtn:active{transform:scale(0.92);background:#e2e8f0;}
.modalBtn{padding:12px 24px;font-size:15px;font-weight:600;border:none;border-radius:10px;
    margin:0 4px;min-width:90px;cursor:pointer;}
.sendBtn{background:#007aff;color:#fff;}
.sendBtn:active{transform:scale(0.95);}
.cancelBtn{background:#eef2f7;color:#6b7686;}
.btn-group{display:flex;gap:8px;justify-content:center;}

/* 悬浮侧边栏 */
#deviceSidebar{
    position:fixed;left:0;top:0;width:260px;height:100%;
    background:rgba(255,255,255,0.97);backdrop-filter:blur(16px);
    border-right:1px solid rgba(0,0,0,0.06);
    box-shadow:4px 0 20px rgba(30,50,80,0.18);
    transform:translateX(-100%);transition:transform 0.22s ease;
    z-index:10001;display:flex;flex-direction:column;
}
#deviceSidebar.open{transform:translateX(0);}
.sidebarHeader{
    height:44px;padding:0 10px;display:flex;align-items:center;justify-content:space-between;
    border-bottom:1px solid rgba(0,0,0,0.06);font-size:14px;color:#1f2937;font-weight:600;
}
.sidebarHeader .addBtn{
    width:28px;height:28px;border-radius:8px;border:none;background:#007aff;color:#fff;
    font-size:18px;cursor:pointer;display:flex;align-items:center;justify-content:center;
}
.deviceList{flex:1;overflow-y:auto;padding:8px;}
.deviceItem{
    display:flex;align-items:center;justify-content:space-between;
    padding:10px 8px;margin-bottom:6px;border-radius:8px;
    background:#f6f8fb;border:1px solid #e3e9f1;font-size:13px;color:#1f2937;
    cursor:pointer;gap:6px;
}
.deviceItem.active{background:#e6f0ff;border-color:#007aff;color:#007aff;font-weight:600;}
.deviceItem .delBtn{
    width:22px;height:22px;border:none;border-radius:50%;background:transparent;
    color:#e5484d;font-size:15px;cursor:pointer;
    display:flex;align-items:center;justify-content:center;
    flex:0 0 22px;
}
.deviceItem .delBtn:hover{background:rgba(229,72,77,0.1);}
.deviceItem.fixed .delBtn{display:none;}
#sidebarMask{
    position:fixed;inset:0;background:rgba(0,0,0,0.06);
    z-index:10000;display:none;
}
#sidebarMask.open{display:block;}
.modal-mask{
    position:fixed;inset:0;background:rgba(30,40,60,0.35);
    z-index:10005;display:none;align-items:center;justify-content:center;
}
.modal-mask.open{display:flex;}
.modal-box{
    background:#fff;border-radius:14px;padding:18px;width:90%;max-width:360px;
    box-shadow:0 20px 60px rgba(30,50,80,0.25);
}
.modal-box input{
    width:100%;box-sizing:border-box;padding:12px 14px;border-radius:10px;
    border:1px solid #dde3ec;background:#f6f8fb;font-size:15px;outline:none;
    margin:10px 0 14px;
}
.modal-box input:focus{border-color:#007aff;background:#fff;}
</style>
</head>
<body>
<div id="stage">
    <div id="imgWrap">
        <img id="stream" src="/mjpeg_stream">
        <div id="cursor">
            <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                <path d="M4 2 L4 20 L9 15 L12 22 L15 20 L12 14 L19 14 Z"
                      fill="#1f2937" stroke="#ffffff" stroke-width="1.4" stroke-linejoin="round"/>
            </svg>
        </div>
    </div>
</div>

<div id="sidebarMask"></div>
<div id="deviceSidebar">
    <div class="sidebarHeader">
        <span>设备列表</span>
        <button class="addBtn" id="addDeviceBtn" title="添加设备">+</button>
    </div>
    <div class="deviceList" id="deviceList"></div>
</div>

<div class="modal-mask" id="addDeviceModal">
    <div class="modal-box">
        <div style="font-size:15px;font-weight:600;color:#1f2937;">添加设备</div>
        <input type="text" id="newDeviceIp" placeholder="输入设备 IP，如 192.168.0.108" autocomplete="off">
        <div class="btn-group">
            <button class="modalBtn sendBtn" id="addDeviceConfirm">确定</button>
            <button class="modalBtn cancelBtn" id="addDeviceCancel">取消</button>
        </div>
    </div>
</div>

<div class="modal-mask" id="devicePwdModal">
    <div class="modal-box">
        <div style="font-size:15px;font-weight:600;color:#1f2937;">设备需要密码</div>
        <input type="password" id="newDevicePwd" placeholder="请输入访问密码" autocomplete="off">
        <div class="btn-group">
            <button class="modalBtn sendBtn" id="devicePwdConfirm">确定</button>
            <button class="modalBtn cancelBtn" id="devicePwdCancel">取消</button>
        </div>
    </div>
</div>

<div id="bottomBar">
    <button class="barBtn" id="deviceToggleBtn" title="设备列表">☰</button>
    <button class="barBtn" id="kbBtn" onclick="showInputModal(true)" title="键盘">⌨</button>
</div>

<div id="inputModal">
    <div id="inputBoxWrap">
        <div id="inputRow">
            <input type="text" id="textInput" placeholder="输入文字，发送到电脑..." autocomplete="off">
            <button id="backspaceBtn" onclick="sendBackspace()" title="退格">←</button>
        </div>
        <div class="btn-group">
            <button class="modalBtn sendBtn" onclick="sendTextToPC()">确定</button>
            <button class="modalBtn cancelBtn" onclick="hideInputModal()">取消</button>
        </div>
    </div>
</div>
<script>
const streamImg = document.getElementById("stream");
const imgWrap   = document.getElementById("imgWrap");
const stage     = document.getElementById("stage");
const cursorEl  = document.getElementById("cursor");
const kbBtn     = document.getElementById("kbBtn");
const pcW = %SCREEN_WIDTH%;
const pcH = %SCREEN_HEIGHT%;

const SELF_HOST = window.location.host;
let devices = [];
let currentDevice = SELF_HOST;
let currentBase = window.location.origin;

function loadDevices(){
    try{
        const raw = localStorage.getItem("remotelink_devices");
        if(raw){
            const arr = JSON.parse(raw);
            if(Array.isArray(arr)) devices = arr;
        }
    }catch(e){ devices = []; }
    if(!devices.some(d => d.host === SELF_HOST)){
        devices.unshift({host: SELF_HOST, fixed: true, pwd: ""});
    }else{
        devices.forEach(d => { if(d.host === SELF_HOST) d.fixed = true; });
    }
    if(!devices.some(d => d.host === currentDevice)){
        currentDevice = SELF_HOST;
    }
}
function saveDevices(){
    localStorage.setItem("remotelink_devices", JSON.stringify(devices));
}
function getCurrentPwd(){
    const d = devices.find(x => x.host === currentDevice);
    return d && d.pwd ? d.pwd : "";
}
function withPwd(url){
    const p = getCurrentPwd();
    if(!p) return url;
    return url + (url.includes("?") ? "&" : "?") + "pwd=" + encodeURIComponent(p);
}
function normalizeHost(input){
    let h = (input || "").trim();
    if(!h) return "";
    h = h.replace(/^https?:\/\//i, "").replace(/\/.*$/, "");
    if(!h.includes(":")) h += ":5000";
    return h;
}
function renderDeviceList(){
    const box = document.getElementById("deviceList");
    box.innerHTML = "";
    devices.forEach(d => {
        const item = document.createElement("div");
        item.className = "deviceItem" + (d.host === currentDevice ? " active" : "");
        if(d.fixed) item.classList.add("fixed");
        const name = document.createElement("span");
        name.textContent = d.host;
        item.appendChild(name);

        const del = document.createElement("button");
        del.className = "delBtn";
        del.textContent = "×";
        del.title = "删除设备";
        del.onclick = (e)=>{
            e.stopPropagation();
            if(d.fixed) return;
            if(confirm("确定删除设备 " + d.host + " 吗？")){
                devices = devices.filter(x => x.host !== d.host);
                saveDevices();
                if(currentDevice === d.host){
                    switchToDevice(SELF_HOST);
                }else{
                    renderDeviceList();
                }
            }
        };
        item.appendChild(del);

        item.onclick = ()=>{
            if(d.host === currentDevice) return;
            switchToDevice(d.host);
        };
        box.appendChild(item);
    });
}
function switchToDevice(host){
    currentDevice = host;
    currentBase = "http://" + host;
    renderDeviceList();
    streamImg.src = currentBase + withPwd("/mjpeg_stream") + (withPwd("/mjpeg_stream").includes("?") ? "&" : "?") + "t=" + Date.now();
    refreshCursor();
    closeSidebar();
}

const sidebar = document.getElementById("deviceSidebar");
const mask = document.getElementById("sidebarMask");
function openSidebar(){
    sidebar.classList.add("open");
    mask.classList.add("open");
}
function closeSidebar(){
    sidebar.classList.remove("open");
    mask.classList.remove("open");
}
document.getElementById("deviceToggleBtn").onclick = (e)=>{
    e.stopPropagation();
    if(sidebar.classList.contains("open")) closeSidebar(); else openSidebar();
};
mask.onclick = closeSidebar;

function probeDevice(base){
    return fetch(base + "/focus_state", {cache:"no-store", mode:"cors"})
        .then(r=>{
            if(r.status === 401) return "auth";
            if(r.ok) return "ok";
            return "fail";
        })
        .catch(()=> "fail");
}

const addModal = document.getElementById("addDeviceModal");
const pwdModal = document.getElementById("devicePwdModal");
let pendingHost = "";
let pendingBase = "";

document.getElementById("addDeviceBtn").onclick = (e)=>{
    e.stopPropagation();
    document.getElementById("newDeviceIp").value = "";
    addModal.classList.add("open");
    setTimeout(()=>document.getElementById("newDeviceIp").focus(), 50);
};
document.getElementById("addDeviceCancel").onclick = ()=>addModal.classList.remove("open");
document.getElementById("addDeviceConfirm").onclick = async ()=>{
    const host = normalizeHost(document.getElementById("newDeviceIp").value);
    if(!host){ alert("请输入设备 IP"); return; }
    const base = "http://" + host;
    const btn = document.getElementById("addDeviceConfirm");
    btn.disabled = true; btn.textContent = "检测中...";
    const status = await probeDevice(base);
    btn.disabled = false; btn.textContent = "确定";

    if(status === "fail"){
        alert("连接失败：IP 错误或设备未启动");
        return;
    }
    pendingHost = host;
    pendingBase = base;
    addModal.classList.remove("open");

    if(status === "auth"){
        document.getElementById("newDevicePwd").value = "";
        pwdModal.classList.add("open");
        setTimeout(()=>document.getElementById("newDevicePwd").focus(), 50);
    }else{
        const existing = devices.find(d => d.host === host);
        if(!existing){
            devices.push({host: host, fixed: false, pwd: ""});
            saveDevices();
        }
        switchToDevice(host);
    }
};
document.getElementById("devicePwdCancel").onclick = ()=>pwdModal.classList.remove("open");
document.getElementById("devicePwdConfirm").onclick = async ()=>{
    const pwd = document.getElementById("newDevicePwd").value;
    if(!pwd.trim()){ alert("请输入密码"); return; }
    const btn = document.getElementById("devicePwdConfirm");
    btn.disabled = true; btn.textContent = "验证中...";
    try{
        const res = await fetch(pendingBase + "/checkpwd", {
            method: "POST",
            headers: {"Content-Type": "application/x-www-form-urlencoded"},
            body: "pwd=" + encodeURIComponent(pwd),
            mode: "cors",
            credentials: "include"
        });
        const d = await res.json();
        if(d.ok){
            pwdModal.classList.remove("open");
            const existing = devices.find(x => x.host === pendingHost);
            if(existing){
                existing.pwd = pwd;
            }else{
                devices.push({host: pendingHost, fixed: false, pwd: pwd});
            }
            saveDevices();
            switchToDevice(pendingHost);
        }else{
            alert("密码错误，请重试");
        }
    }catch(e){
        alert("验证失败：设备不可达或跨域受限");
    }finally{
        btn.disabled = false; btn.textContent = "确定";
    }
};

loadDevices();
renderDeviceList();

function fitImage(){
    const availW = stage.clientWidth;
    const availH = stage.clientHeight;
    const scale = Math.min(availW / pcW, availH / pcH);
    imgWrap.style.width  = Math.floor(pcW * scale) + "px";
    imgWrap.style.height = Math.floor(pcH * scale) + "px";
}
fitImage();
window.addEventListener("resize", ()=>{ fitImage(); refreshCursor(); });
window.addEventListener("orientationchange", ()=>setTimeout(()=>{ fitImage(); refreshCursor(); }, 200));

function post(path, body){
    const data = JSON.stringify(body);
    const url = currentBase + withPwd(path);
    if(navigator.sendBeacon){
        try{
            const blob = new Blob([data], {type:"application/json"});
            if(navigator.sendBeacon(url, blob)) return;
        }catch(e){}
    }
    fetch(url, {method:"POST",headers:{"Content-Type":"application/json"},body:data,keepalive:true}).catch(()=>{});
}
function toPc(clientX, clientY){
    const rect = imgWrap.getBoundingClientRect();
    return {x:(clientX - rect.left) / rect.width * pcW, y:(clientY - rect.top) / rect.height * pcH};
}
function refreshCursor(){
    fetch(currentBase + withPwd("/cursorpos"), {cache:"no-store", keepalive:true})
        .then(r=>r.json())
        .then(d=>{
            if(d && typeof d.x === "number"){
                const rect = imgWrap.getBoundingClientRect();
                cursorEl.style.left = ((d.x / pcW) * rect.width ) + "px";
                cursorEl.style.top  = ((d.y / pcH) * rect.height) + "px";
            }
        }).catch(()=>{});
}
setInterval(refreshCursor, 120);
refreshCursor();

let longPressTimer = null;
let touchStartX = 0, touchStartY = 0;
let startPcX = 0, startPcY = 0;
let isLongPress = false, isDrag = false;
let twoFingerStartY = null, lastWheelY = null;
let wheelAcc = 0, wheelRAF = null;
let suppressClickUntil = 0;
let lastTapTime = 0, lastTapX = 0, lastTapY = 0;
const MOVE_THRESHOLD = 10, DOUBLE_TAP_MS = 300, DOUBLE_TAP_DIST = 30;
let pendingMove = null, dragTimer = null;
function queueDrag(x, y){
    pendingMove = {x, y};
    if(dragTimer) return;
    dragTimer = setTimeout(()=>{
        dragTimer = null;
        if(pendingMove){
            post("/mousedrag", pendingMove);
            pendingMove = null;
        }
    }, 50);
}
document.addEventListener("contextmenu", e=>e.preventDefault(), {passive:false});
streamImg.addEventListener("touchstart", function(e){
    e.preventDefault();
    if(e.touches.length === 1){
        const t = e.touches[0];
        touchStartX = t.clientX; touchStartY = t.clientY;
        isLongPress = false; isDrag = false; pendingMove = null;
        clearTimeout(longPressTimer);
        const p = toPc(t.clientX, t.clientY);
        startPcX = p.x; startPcY = p.y;
        longPressTimer = setTimeout(()=>{ isLongPress = true; post("/mouseclick", {x:startPcX, y:startPcY, button:"right"}); }, 500);
    }else if(e.touches.length === 2){
        clearTimeout(longPressTimer);
        twoFingerStartY = (e.touches[0].clientY + e.touches[1].clientY) / 2;
        lastWheelY = twoFingerStartY; wheelAcc = 0;
    }
}, {passive:false});
streamImg.addEventListener("touchmove", function(e){
    e.preventDefault();
    if(isLongPress) return;
    if(e.touches.length === 1){
        clearTimeout(longPressTimer);
        const t = e.touches[0];
        const dist = Math.hypot(t.clientX - touchStartX, t.clientY - touchStartY);
        if(dist > MOVE_THRESHOLD){
            if(!isDrag){ isDrag = true; post("/dragstart", {x:startPcX, y:startPcY}); }
            const p = toPc(t.clientX, t.clientY);
            queueDrag(p.x, p.y);
        }
    }else if(e.touches.length === 2){
        clearTimeout(longPressTimer);
        const nowY = (e.touches[0].clientY + e.touches[1].clientY) / 2;
        if(lastWheelY !== null){
            wheelAcc += (nowY - lastWheelY); lastWheelY = nowY;
            if(wheelRAF) return;
            wheelRAF = requestAnimationFrame(()=>{ wheelRAF = null; const d = wheelAcc; wheelAcc = 0; if(Math.abs(d) > 1) post("/mousewheel", {dy: d * 2.0}); });
        }
    }
}, {passive:false});
streamImg.addEventListener("touchend", function(e){
    clearTimeout(longPressTimer);
    if(dragTimer){ clearTimeout(dragTimer); dragTimer = null; }
    if(pendingMove){ post("/mousedrag", pendingMove); pendingMove = null; }
    if(isLongPress){ isLongPress = false; suppressClickUntil = Date.now() + 120; return; }
    if(isDrag){ isDrag = false; post("/dragend", {}); suppressClickUntil = Date.now() + 120; return; }
    if(e.changedTouches.length === 1){
        const t = e.changedTouches[0];
        const dist = Math.hypot(t.clientX - touchStartX, t.clientY - touchStartY);
        if(dist < MOVE_THRESHOLD){
            const now = Date.now();
            if(now - lastTapTime < DOUBLE_TAP_MS && Math.hypot(t.clientX - lastTapX, t.clientY - lastTapY) < DOUBLE_TAP_DIST){
                lastTapTime = 0;
                const p = toPc(t.clientX, t.clientY);
                post("/mousedoubleclick", {x:p.x, y:p.y});
                suppressClickUntil = Date.now() + 120;
            }else{
                const p = toPc(t.clientX, t.clientY);
                post("/mouseclick", {x:p.x, y:p.y, button:"left"});
                lastTapTime = now; lastTapX = t.clientX; lastTapY = t.clientY;
                suppressClickUntil = Date.now() + 120;
            }
        }
    }
}, {passive:false});
streamImg.addEventListener("click", function(e){
    if(Date.now() < suppressClickUntil) return;
    const p = toPc(e.clientX, e.clientY);
    post("/mouseclick", {x:p.x, y:p.y, button:"left"});
});

let focusWasEditing = false;
function pollFocus(){
    fetch(currentBase + withPwd("/focus_state"), {cache:"no-store", keepalive:true}).then(r=>r.json()).then(d=>{
        const editing = !!(d && d.editing);
        if(editing && !focusWasEditing) kbBtn.classList.add("hint");
        else if(!editing) kbBtn.classList.remove("hint");
        focusWasEditing = editing;
    }).catch(()=>{});
}
setInterval(pollFocus, 300);

const modal = document.getElementById("inputModal");
const textInput = document.getElementById("textInput");
function showInputModal(clearText){
    modal.style.display = "flex";
    kbBtn.classList.remove("hint");
    setTimeout(()=>{ textInput.focus(); if(clearText) textInput.value = ""; }, 80);
}
function hideInputModal(){ modal.style.display = "none"; textInput.value = ""; }
function sendBackspace(){
    post("/keypress", {key:"backspace"});
    if(textInput.value.length > 0) textInput.value = textInput.value.slice(0, -1);
}
async function sendTextToPC(){
    let txt = textInput.value;
    if(!txt) return;
    try{
        const res = await fetch(currentBase + withPwd("/sendtext"),{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:txt}),keepalive:true});
        if(await res.text() === "ok"){ textInput.value = ""; textInput.focus(); }
        else alert("发送失败，请重试");
    }catch(err){ alert("网络请求失败，检查同一局域网"); }
}
</script>
</body>
</html>
"""


# ===================== 工具函数 =====================
def get_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def clamp(v, lo, hi):
    return max(lo, min(int(v), hi))


def generate_mjpg():
    target_interval = 1.0 / 25.0
    while server_running:
        t0 = time.time()
        try:
            with screen_lock:
                sct_img = _sct.grab(_monitor)
                img = Image.frombytes("RGB", sct_img.size, sct_img.rgb)
            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=30)
            frame = buf.getvalue()
            buf.close()
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        except Exception:
            pass
        elapsed = time.time() - t0
        if elapsed < target_interval:
            time.sleep(target_interval - elapsed)


# ===================== 路由 =====================
def is_authorized():
    if access_password == "":
        return True
    if session.get("login"):
        return True
    pwd = request.args.get("pwd") or request.headers.get("X-PWD") or ""
    if pwd and hmac.compare_digest(pwd, access_password):
        return True
    return False


def check_auth_html(next_path="/"):
    global server_running
    if not server_running:
        return "服务已关闭，无法访问"
    if is_authorized():
        return None
    return render_template_string(HTML_LOGIN.replace("{{NEXT}}", next_path))


@app.route("/checkpwd", methods=["POST"])
def check_pwd():
    pwd = request.form.get("pwd", "")
    global access_password
    if access_password == "" or hmac.compare_digest(pwd, access_password):
        session["login"] = True
        return jsonify({"ok": True})
    return jsonify({"ok": False})


@app.route("/")
def mobile_panel():
    auth = check_auth_html("/")
    if auth:
        return auth
    return render_template_string(HTML_MOBILE_CTRL)


@app.route("/screenview")
def screen_view():
    auth = check_auth_html("/screenview")
    if auth:
        return auth
    w, h = pyautogui.size()
    page = HTML_SCREEN.replace("%SCREEN_WIDTH%", str(w)).replace("%SCREEN_HEIGHT%", str(h))
    return page


@app.route('/mjpeg_stream')
def mjpeg_stream():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    return Response(generate_mjpg(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route("/cursorpos")
def cursor_pos():
    if not server_running:
        return jsonify({"x": 0, "y": 0})
    if not is_authorized():
        return jsonify({"error": "unauthorized"}), 401
    try:
        x, y = pyautogui.position()
        return jsonify({"x": int(x), "y": int(y)})
    except Exception:
        return jsonify({"x": 0, "y": 0})


@app.route("/focus_state")
def focus_state_route():
    if not is_authorized():
        return jsonify({"error": "unauthorized"}), 401
    with focus_lock:
        return jsonify({"editing": bool(focus_state["editing"])})


@app.route("/mouseclick", methods=["POST"])
def mouse_click():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        d = request.get_json(force=True)
        sw, sh = pyautogui.size()
        x = clamp(float(d["x"]), 0, sw - 1)
        y = clamp(float(d["y"]), 0, sh - 1)
        btn = d.get("button", "left")
        with mouse_lock:
            pyautogui.moveTo(x, y, duration=0)
            if btn == "left":
                pyautogui.click(x, y, button="left")
            elif btn == "right":
                pyautogui.rightClick(x, y)
        return "ok"
    except Exception as e:
        return str(e), 500


@app.route("/mousedoubleclick", methods=["POST"])
def mouse_doubleclick():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        d = request.get_json(force=True)
        sw, sh = pyautogui.size()
        x = clamp(float(d["x"]), 0, sw - 1)
        y = clamp(float(d["y"]), 0, sh - 1)
        with mouse_lock:
            pyautogui.doubleClick(x, y, button="left")
        return "ok"
    except Exception as e:
        return str(e), 500


@app.route("/dragstart", methods=["POST"])
def drag_start():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        d = request.get_json(force=True)
        sw, sh = pyautogui.size()
        x = clamp(float(d["x"]), 0, sw - 1)
        y = clamp(float(d["y"]), 0, sh - 1)
        with drag_lock:
            pyautogui.moveTo(x, y, duration=0)
            pyautogui.mouseDown(button="left")
        return "ok"
    except Exception as e:
        return str(e), 500


@app.route("/mousedrag", methods=["POST"])
def mouse_drag():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        d = request.get_json(force=True)
        sw, sh = pyautogui.size()
        x = clamp(float(d["x"]), 0, sw - 1)
        y = clamp(float(d["y"]), 0, sh - 1)
        pyautogui.moveTo(x, y, duration=0)
        return "ok"
    except Exception as e:
        return str(e), 500


@app.route("/dragend", methods=["POST"])
def drag_end():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        with drag_lock:
            pyautogui.mouseUp(button="left")
        return "ok"
    except Exception as e:
        return str(e), 500


@app.route("/mousewheel", methods=["POST"])
def mouse_wheel():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        d = request.get_json(force=True)
        dy = float(d["dy"])
        scroll_amount = -int(dy / 2.2)
        if scroll_amount != 0:
            pyautogui.scroll(scroll_amount)
        return "ok"
    except Exception as e:
        return str(e), 500


@app.route("/keypress", methods=["POST"])
def key_press():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        d = request.get_json(force=True)
        key = d.get("key", "")
        if key in ("backspace", "enter", "esc", "tab"):
            pyautogui.press(key)
            return "ok"
        return "unsupported", 400
    except Exception as e:
        return str(e), 500


@app.route("/sendtext", methods=["POST"])
def send_text():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        data = request.get_json(force=True)
        text = data.get("text", "")
        if text == "":
            return "ok"
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        return "ok"
    except Exception as e:
        print("文字发送报错：", e)
        return "fail"


@app.route("/openosk", methods=["POST"])
def open_osk():
    if not server_running:
        return "服务已停止", 503
    if not is_authorized():
        return "未授权", 401
    try:
        if sys.platform == "win32":
            osk_path = r"C:\Windows\System32\osk.exe"
            if os.path.exists(osk_path):
                os.startfile(osk_path)
            else:
                subprocess.Popen(["osk.exe"])
            return "ok"
        return "unsupported", 400
    except Exception as e:
        print("打开屏幕键盘失败：", e)
        return str(e), 500


# ===================== Tkinter GUI =====================
class MainGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("RemoteLink")
        self.root.geometry("720x540")
        self.root.resizable(False, False)
        set_window_icon(self.root)
        self.root.configure(bg="#f2f6fb")

        main_frame = tk.Frame(root, bg="#f2f6fb")
        main_frame.pack(fill="both", expand=True, padx=30, pady=20)

        title = tk.Label(main_frame, text="RemoteLink",
                         font=("微软雅黑", 22, "bold"), bg="#f2f6fb", fg="#1f2937")
        title.pack(anchor="center", pady=(0, 6))

        subtitle = tk.Label(main_frame, text="同一局域网内，手机远程控制电脑",
                            font=("微软雅黑", 11), bg="#f2f6fb", fg="#8b95a5")
        subtitle.pack(pady=(0, 20))

        btn_frame = tk.Frame(main_frame, bg="#f2f6fb")
        btn_frame.pack(fill="x", pady=8)

        self.btn_start = tk.Button(btn_frame, text="▶ 启动控制",
                                   font=("微软雅黑", 13, "bold"),
                                   bg="#007aff", fg="white",
                                   activebackground="#0062cc", activeforeground="white",
                                   relief="flat", cursor="hand2",
                                   padx=30, pady=12, bd=0,
                                   command=self.start_service)
        self.btn_start.pack(side="left", padx=(0, 12), expand=True, fill="x")

        self.btn_stop = tk.Button(btn_frame, text="⏹ 停止控制",
                                  font=("微软雅黑", 13, "bold"),
                                  bg="#eef2f7", fg="#8b95a5",
                                  activebackground="#e2e8f0", activeforeground="#6b7686",
                                  relief="flat", cursor="hand2",
                                  padx=30, pady=12, bd=0,
                                  command=self.stop_service)
        self.btn_stop.pack(side="right", expand=True, fill="x")

        info_label = tk.Label(main_frame, text="📋 状态信息",
                              font=("微软雅黑", 12), bg="#f2f6fb", fg="#8b95a5")
        info_label.pack(anchor="w", pady=(16, 4))

        self.info_text = tk.Text(main_frame, height=10, width=75,
                                 font=("Consolas", 10),
                                 bg="#ffffff", fg="#3a4a5e",
                                 relief="flat", bd=0,
                                 highlightthickness=1,
                                 highlightbackground="#dde3ec",
                                 insertbackground="#3a4a5e")
        self.info_text.pack(fill="both", expand=True, pady=(0, 10))
        self.info_text.insert(tk.END, "🔹 服务未启动\n点击「启动控制」开始")
        self.info_text.config(state=tk.DISABLED)

        status_frame = tk.Frame(main_frame, bg="#ffffff", height=30,
                                highlightthickness=1, highlightbackground="#dde3ec")
        status_frame.pack(fill="x", pady=(0, 0))

        self.status_dot = tk.Label(status_frame, text="●", font=("微软雅黑", 14),
                                   bg="#ffffff", fg="#c3ccd8")
        self.status_dot.pack(side="left", padx=(8, 4))

        self.status_label = tk.Label(status_frame, text="未连接",
                                     font=("微软雅黑", 10),
                                     bg="#ffffff", fg="#8b95a5")
        self.status_label.pack(side="left")

        self.update_buttons(False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def update_buttons(self, running):
        if running:
            self.btn_start.config(state=tk.DISABLED, bg="#eef2f7", fg="#b8c2cf")
            self.btn_stop.config(state=tk.NORMAL, bg="#ff3b30", fg="#ffffff",
                                 activebackground="#e02b20", activeforeground="#ffffff")
            self.status_dot.config(fg="#2ecc71")
            self.status_label.config(text="运行中", fg="#2ecc71")
        else:
            self.btn_start.config(state=tk.NORMAL, bg="#007aff", fg="#ffffff",
                                  activebackground="#0062cc", activeforeground="#ffffff")
            self.btn_stop.config(state=tk.DISABLED, bg="#eef2f7", fg="#b8c2cf",
                                 activebackground="#eef2f7", activeforeground="#b8c2cf")
            self.status_dot.config(fg="#c3ccd8")
            self.status_label.config(text="未连接", fg="#8b95a5")

    def update_info(self, msg):
        self.info_text.config(state=tk.NORMAL)
        self.info_text.delete(1.0, tk.END)
        self.info_text.insert(tk.END, msg)
        self.info_text.config(state=tk.DISABLED)

    def start_service(self):
        global server_running, access_password, web_thread, waitress_server, focus_state
        if server_running:
            messagebox.showinfo("提示", "服务已经在运行中")
            return

        res = messagebox.askyesno("密码设置", "是否设置访问密码？")
        if res:
            pwd = simpledialog.askstring("设置访问密码", "请输入密码：", show='*')
            access_password = pwd.strip() if pwd else ""
            if not access_password:
                messagebox.showwarning("注意", "未设置密码，同一局域网内任何人都可控制你的电脑！\n请仅在可信网络使用。")
        else:
            access_password = ""
            messagebox.showwarning("注意", "未设置密码，同一局域网内任何人都可控制你的电脑！\n请仅在可信网络使用。")

        try:
            waitress_server = waitress.create_server(app, host="0.0.0.0", port=PORT)
        except Exception as e:
            messagebox.showerror("启动失败", f"端口 {PORT} 可能被占用：\n{e}")
            return

        server_running = True
        focus_state["editing"] = False
        threading.Thread(target=focus_watcher, daemon=True).start()
        web_thread = threading.Thread(target=waitress_server.run, daemon=True)
        web_thread.start()
        time.sleep(0.5)

        ip = get_ip()
        url = f"http://{ip}:{PORT}"
        msg = "✅ 服务已启动\n"
        msg += f"📱 访问地址: {url}\n"
        msg += f"🖥️ 屏幕直连: {url}/screenview\n\n"
        if access_password:
            msg += f"🔑 访问密码: {access_password}\n"
            msg += "   （控制电脑需输入此密码）\n"
        else:
            msg += "⚠️ 未设置密码 (仅限可信网络使用)\n"
        msg += "\n📖 操作说明:\n"
        msg += "  • 单指轻点 = 左键单击（快速连点=双击）\n"
        msg += "  • 长按画面(0.5s) = 鼠标右键\n"
        msg += "  • 单指按住滑动 = 拖动窗口\n"
        msg += "  • 双指上下滑动 = 页面滚动\n"
        msg += "  • 画面上的光标 = 电脑鼠标实时位置\n"
        msg += "  • 底部 ⌨ = 文字输入\n"
        msg += "  • 底部 ☰ = 设备侧边栏\n"
        msg += "\n⚠️ 保持本窗口运行，关闭窗口控制将断开"
        self.update_info(msg)
        self.update_buttons(True)

    def stop_service(self):
        global server_running, waitress_server, web_thread
        if not server_running:
            messagebox.showinfo("提示", "服务尚未启动")
            return
        server_running = False
        srv = waitress_server
        waitress_server = None
        if srv is not None:
            try:
                srv.close()
            except Exception:
                pass
        if web_thread is not None and web_thread.is_alive():
            web_thread.join(timeout=2.0)
        web_thread = None
        self.update_info("⏹ 服务已停止\n\n你可以再次点击「启动控制」重新开启")
        self.update_buttons(False)

    def on_close(self):
        global server_running, waitress_server
        if server_running:
            server_running = False
            srv = waitress_server
            waitress_server = None
            if srv is not None:
                try:
                    srv.close()
                except Exception:
                    pass
            time.sleep(0.2)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app_gui = MainGUI(root)
    root.mainloop()
