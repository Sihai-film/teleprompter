# 提词器 · Teleprompter

**字排好就定死不乱跳，鼠标滚一格走一步，念错了往回滚就退回去。开源、免费、不联网。**

用 iPhone 拍口播：稿子叠在取景画面上，电脑上用鼠标滚轮（或翻页笔、键盘）控制字往哪走；手机画面实时投到电脑，录好的视频边录边传，直接存到电脑桌面。Windows 和 Mac 都能用。

> **English:** A free, open-source teleprompter for talking-head videos. Your iPhone is the camera (script overlaid on the viewfinder); your Windows or Mac computer is the remote — every mouse-wheel notch moves the script a fixed step, scroll back to go back. Line breaks are locked once you start shooting, so the text never reflows or jumps. Everything runs on your local Wi-Fi: no account, no cloud, no install (Windows build ships its own Python; Mac uses the system Python 3). Download from [Releases](../../releases), double-click the launcher, scan the QR code with your iPhone. MIT licensed.

| 电脑控制台 | 手机拍摄页 |
|---|---|
| ![电脑控制台](docs/console.png) | <img src="docs/phone.png" width="260" alt="手机拍摄页"> |

<!-- 截图占位：上面两张是测试画面（假摄像头），以后换成实拍截图 / 演示动图 -->

## 为什么做这个

市面上的提词器我都用过，拍口播总有三个毛病：

1. **乱行**：转个屏、改个字号，一句话就被拆到别处，眼睛找不到念到哪了。
2. **自动滚动跟不上语速**：说快了字没到，说慢了字跑了，停顿一下就全乱。
3. **AI 跟读有延迟，还退不回去**：念错一句想重来，它已经跳走了，只能从头找。

所以这个提词器反过来做：

- **排版锁死**：进拍摄页那一刻，每行几个字就定了，滚动时绝不重排；你在稿子里怎么换行，拍的时候就怎么换行，不会按句号自己拆行。
- **滚一格走一步**：不自动滚。鼠标滚轮每滚一格只走固定的一小步（默认 0.3 行，控制台右上角可调 0.1～1 行），不管鼠标灵敏度多高都一样。
- **念错往回滚**：往回滚一格就退回一格，重念那句就行。
- **多屏一致**：电脑控制台、别的手机/平板都照抄拍摄手机排好的每一行，所有屏幕看到的完全一样。

## 下载和安装

到 [Releases](../../releases) 下载对应系统的压缩包：

| 系统 | 下载 | 需要什么 |
|---|---|---|
| Windows 10 / 11 | `teleprompter-windows-v1.0.0.zip` | 什么都不用装（自带 Python） |
| macOS | `teleprompter-mac-v1.0.0.zip` | 系统自带的 Python 3（没有的话第一次会提示装「命令行开发者工具」，点安装即可） |

手机：iPhone + Safari（iOS 15 以上）。电脑和手机连**同一个 Wi-Fi**。

### Windows

1. 把压缩包**整个解压**（右键 → 全部解压），别在压缩包里直接双击。
2. 双击 `启动提词器.bat`。
   - 第一次会弹出「是否允许此应用对你的设备进行更改」，点 **是**（让手机能连进电脑，只问一次）。
   - 如果出现「Windows 已保护你的电脑」，点「更多信息」→「仍要运行」。
3. 电脑会自动打开控制台网页。黑窗口别关，关掉就停止了。

### Mac

1. 双击压缩包解压。
2. 双击 `启动提词器.command`。
   - 提示「无法验证开发者」：打开 **系统设置 → 隐私与安全性**，拉到下面点 **仍要打开**，再双击一次。（老版本 macOS：按住 control 点文件 → 打开。）
   - 提示安装「命令行开发者工具」：点 **安装**，装好后再双击一次。
   - 弹出「是否允许 Python 接受传入网络连接」：点 **允许**。
3. 电脑会自动打开控制台网页。终端窗口别关，关掉（或按 Ctrl+C）就停止了。

## 手机怎么连

1. 电脑控制台上点 **📱 手机扫码连接**，用 iPhone 相机扫二维码，在 Safari 里打开。
   （也可以在 Safari 地址栏手动输入启动窗口里显示的 `https://192.168.x.x:8443` 地址。）
2. 第一次会提示「此连接非私人连接」：点「显示详细信息」→「访问此网站」。
   （证书是你电脑第一次运行时自己生成的，只在你家局域网里用；不用 https 手机网页打不开摄像头。）
3. 允许使用相机和麦克风。
4. 在手机上贴稿子、点 **开始拍摄**。之后在电脑控制台里滚鼠标滚轮，手机上的字跟着走。
5. 录好的视频边录边传，录完直接出现在电脑**桌面**上：`口播_日期_时间.mp4`。

小技巧：Safari 点分享 →「添加到主屏幕」，以后从桌面图标打开就是全屏，没有地址栏。

## 快捷键

| 操作 | 电脑控制台 | 手机拍摄页（接键盘/翻页笔，或电脑上打开拍摄页时） |
|---|---|---|
| 往下走一步 / 往回退一步 | 鼠标滚轮 下 / 上 | 鼠标滚轮 下 / 上、手指拖动 |
| 往下 / 往上一行 | ↓ / ↑ | ↓ / ↑ |
| 往下 / 往上三行 | — | PageDown（或空格）/ PageUp |
| 开始 / 停止录制 | 鼠标右键、R、「开始录制」按钮 | 鼠标右键、R、红色按钮 |
| 回到开头 | Home、「回到开头」按钮 | Home、鼠标中键 |
| 跳到结尾 | — | End |

翻页笔一般发的是 PageDown / PageUp 或 ↓ / ↑，直接能用。

## 常见问题

**手机打不开地址 / 一直转圈**
- 手机和电脑是不是同一个 Wi-Fi？访客网络、手机流量、开了「AP 隔离」的公司网络都不行。
- 启动窗口里有好几个地址就一个一个试。
- Windows：关掉黑窗口重开，弹出的权限窗口一定点「是」。Mac：系统设置 → 网络 → 防火墙，如果开着，确认 Python 是「允许传入连接」。
- 电脑开了代理/VPN 的「TUN 模式」有时会挡局域网，先关掉试试。

**手机提示「此连接非私人连接」**
正常，点「显示详细信息」→「访问此网站」即可。

**手机上没有画面 / 打不开摄像头**
必须用 `https://` 地址、在 Safari 里打开，并允许相机和麦克风。如果之前点了「不允许」：iPhone 设置 → Safari → 相机 / 麦克风 → 改成「询问」或「允许」。

**滚一格走得太多 / 太少**
控制台右上角「滚一格走」拖动调节（0.1～1 行）；手机拍摄页右上角「调整」里也有。

**字号、位置、底色怎么调**
手机拍摄页点右上角「调整」，对着取景画面边看边调；电脑控制台左下角也能调，实时同步到手机。

**视频存在哪？**
电脑桌面。录的时候就在一段一段往电脑传，录完即完整。

**会上传我的稿子或视频吗？**
不会。程序只在你电脑上开一个本地服务，手机直接连电脑，不经过任何服务器，不需要账号。

**8443 / 8080 端口被占用**
启动时提示「已经在运行了」说明另一个窗口还开着，关掉它再开。

## 卸载

- **Windows**：删掉解压出来的文件夹即可。想清干净的话再删：
  - 设置和证书：`%LOCALAPPDATA%\提词器`
  - 防火墙规则：管理员 PowerShell 运行 `Remove-NetFirewallRule -DisplayName 提词器`
- **Mac**：删掉解压出来的文件夹，再删 `~/Library/Application Support/提词器`。

录好的视频在桌面上，不会被删。

## 从源码运行 / 自己打包

```text
app/server.py     本地服务（只用 Python 标准库，证书也是它自己生成的）
app/index.html    手机拍摄页（https://<电脑地址>:8443）
app/remote.html   电脑控制台（http://127.0.0.1:8080/remote.html）
app/qrcode.js     二维码（MIT, Kazuhiko Arase）
启动提词器.bat     Windows 启动（必须 CRLF 换行）
启动提词器.command Mac 启动（必须 LF 换行；从源码运行先 chmod +x）
打包.py            生成 Windows / Mac 两个发布包
```

- 直接跑：`python app/server.py`（Python 3.8+，不需要装任何第三方包）。
- 打包：把 python.org 的 Windows embeddable 版放到 `build_cache/python-3.12.x-embed-amd64.zip`，然后 `python 打包.py`，输出在 `dist/`。

数据位置可用环境变量 `TICI_DATA` 改；`--no-browser` 不自动开浏览器，`--no-firewall` 跳过 Windows 防火墙检查。

## 许可

[MIT](LICENSE) © 2026 四海 / SIHAI FILM。欢迎提 Issue 和 PR。
