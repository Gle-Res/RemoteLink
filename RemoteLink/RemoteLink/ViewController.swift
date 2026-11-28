import UIKit
import WebKit

class ViewController: UIViewController, WKNavigationDelegate {

    var ipTextField: UITextField!
    var connectButton: UIButton!
    var errorLabel: UILabel!
    var webView: WKWebView!
    var ipLayout: UIView!

    override func viewDidLoad() {
        super.viewDidLoad()
        setupUI()
    }

    func setupUI() {
        view.backgroundColor = UIColor(red: 242/255, green: 246/255, blue: 251/255, alpha: 1.0)

        // ================= 性能与功能优化核心配置 =================
        let config = WKWebViewConfiguration()
        // 1. 允许内联播放媒体（MJPEG视频流必需）
        config.allowsInlineMediaPlayback = true
        
        // 2. 注入 JS 脚本，解决“控制屏幕”没反应（拦截 window.open），并优化触控
        let jsCode = """
            // 强制拦截弹窗，改为当前页面跳转
            window.open = function(url) {
                window.location.href = url;
                return null;
            };
            // 禁用 iOS 的网页滚动回弹和长按菜单，防止干扰触摸控制
            document.addEventListener('touchmove', function(e) {
                if(e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA') {
                    e.preventDefault();
                }
            }, { passive: false });
            document.addEventListener('contextmenu', function(e) {
                e.preventDefault();
            });
        """
        let userScript = WKUserScript(source: jsCode, injectionTime: .atDocumentStart, forMainFrameOnly: false)
        config.userContentController.addUserScript(userScript)
        
        // 3. 使用默认缓存策略加速图片流加载
        config.websiteDataStore = WKWebsiteDataStore.default()
        
        // 初始化 WebView
        webView = WKWebView(frame: view.bounds, configuration: config)
        
        // 4. WebView 极速渲染优化
        webView.isOpaque = true
        webView.backgroundColor = .black
        webView.scrollView.bounces = false // 禁用回弹
        webView.scrollView.isScrollEnabled = false // 禁用滚动
        webView.isHidden = true
        webView.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        webView.navigationDelegate = self
        view.addSubview(webView)
        // =========================================================

        // IP 输入界面
        ipLayout = UIView(frame: view.bounds)
        view.addSubview(ipLayout)

        let iconLabel = UILabel()
        iconLabel.text = "🖥️"
        iconLabel.font = UIFont.systemFont(ofSize: 72)
        iconLabel.textAlignment = .center

        let titleLabel = UILabel()
        titleLabel.text = "电脑远程控制"
        titleLabel.font = UIFont.boldSystemFont(ofSize: 26)
        titleLabel.textColor = UIColor(red: 31/255, green: 41/255, blue: 55/255, alpha: 1.0)
        titleLabel.textAlignment = .center

        ipTextField = UITextField()
        ipTextField.placeholder = "输入电脑局域网 IP (如 192.168.1.100)"
        ipTextField.borderStyle = .roundedRect
        ipTextField.backgroundColor = .white
        ipTextField.keyboardType = .numbersAndPunctuation
        ipTextField.autocapitalizationType = .none
        ipTextField.autocorrectionType = .no

        connectButton = UIButton(type: .system)
        connectButton.setTitle("确认连接", for: .normal)
        connectButton.setTitleColor(.white, for: .normal)
        connectButton.titleLabel?.font = UIFont.boldSystemFont(ofSize: 18)
        connectButton.backgroundColor = UIColor(red: 0/255, green: 122/255, blue: 255/255, alpha: 1.0)
        connectButton.layer.cornerRadius = 12
        connectButton.addTarget(self, action: #selector(connectTapped), for: .touchUpInside)

        errorLabel = UILabel()
        errorLabel.textColor = .systemRed
        errorLabel.font = UIFont.systemFont(ofSize: 14)
        errorLabel.textAlignment = .center
        errorLabel.numberOfLines = 0
        errorLabel.isHidden = true

        let stackView = UIStackView(arrangedSubviews: [iconLabel, titleLabel, ipTextField, connectButton, errorLabel])
        stackView.axis = .vertical
        stackView.spacing = 24
        stackView.alignment = .center
        stackView.translatesAutoresizingMaskIntoConstraints = false
        ipLayout.addSubview(stackView)

        NSLayoutConstraint.activate([
            stackView.centerXAnchor.constraint(equalTo: ipLayout.centerXAnchor),
            stackView.centerYAnchor.constraint(equalTo: ipLayout.centerYAnchor),
            stackView.widthAnchor.constraint(equalTo: ipLayout.widthAnchor, multiplier: 0.8),
            iconLabel.heightAnchor.constraint(equalToConstant: 80),
            ipTextField.widthAnchor.constraint(equalTo: stackView.widthAnchor),
            ipTextField.heightAnchor.constraint(equalToConstant: 50),
            connectButton.widthAnchor.constraint(equalTo: stackView.widthAnchor),
            connectButton.heightAnchor.constraint(equalToConstant: 50)
        ])
    }

    @objc func connectTapped() {
        view.endEditing(true)

        guard let ip = ipTextField.text?.trimmingCharacters(in: .whitespacesAndNewlines), !ip.isEmpty else {
            showError("请输入 IP 地址")
            return
        }

        errorLabel.isHidden = true
        connectButton.setTitle("连接中...", for: .normal)
        connectButton.isEnabled = false

        // 使用 Socket 检测端口连通性
        checkPort(ip: ip, port: 5000) { [weak self] isReachable in
            guard let self = self else { return }
            DispatchQueue.main.async {
                self.connectButton.setTitle("确认连接", for: .normal)
                self.connectButton.isEnabled = true

                if isReachable {
                    self.ipLayout.isHidden = true
                    self.webView.isHidden = false
                    let urlString = "http://\(ip):5000/"
                    if let url = URL(string: urlString) {
                        // 加上缓存策略，防止加载旧画面
                        let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 10)
                        self.webView.load(request)
                    }
                } else {
                    self.showError("IP 地址不存在，或电脑端服务未启动")
                }
            }
        }
    }

    func showError(_ msg: String) {
        errorLabel.text = msg
        errorLabel.isHidden = false
    }

    func checkPort(ip: String, port: UInt32, completion: @escaping (Bool) -> Void) {
        var addr = sockaddr_in()
        addr.sin_family = sa_family_t(AF_INET)
        addr.sin_port = CFSwapInt16HostToBig(UInt16(port))
        addr.sin_addr.s_addr = inet_addr(ip)

        let socketFD = socket(AF_INET, SOCK_STREAM, 0)
        if socketFD == -1 {
            completion(false)
            return
        }

        var timeout = timeval(tv_sec: 3, tv_usec: 0)
        setsockopt(socketFD, SOL_SOCKET, SO_SNDTIMEO, &timeout, socklen_t(MemoryLayout<timeval>.size))

        let connectResult = withUnsafePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                connect(socketFD, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }

        close(socketFD)
        completion(connectResult == 0)
    }

    // 作为第二道保险，当网页尝试新开窗口时，强制在当前页面加载
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if navigationAction.targetFrame == nil {
            webView.load(navigationAction.request)
        }
        return nil
    }
}
