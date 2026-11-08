# ECS SSH 绿色通道（Windows 11 + Git Bash）

> 华为云官方把「用 .pem 登录」拆成了多页文档 + 多层控制台；这里只保留一条最短路径。
> 目标：在 Git Bash 里登录华为云 Ubuntu ECS。默认用户名 **root**（官方文档明确：Linux ECS 用户名 root）。
> **2026-11-08 实测：没有 `.pem` 时，`ssh -o PubkeyAuthentication=no root@1.95.183.6` + 重置密码可以正常登录；优先走这条。**

## ⚠️ 没有 .pem？先看这里

你给的那页是「**用 .pem 登录**」，它的前提条件写得很清楚：**已获取创建该 ECS 时使用的私钥文件（.pem）**。华为云只保存公钥（KPS），私钥 `.pem` **只在创建密钥对时下载一次，没下载就找不回来**——所以顺着它内嵌的「创建密钥对」链接走，是在新建一把钥匙，不是在找回旧钥匙。

三条出路，按推荐顺序：

### A. 重置密码，用密码 SSH（最快，推荐）

不需要 `.pem`，也不用新建密钥对。

1. 控制台 → 弹性云服务器 ECS → 实例 → 目标实例 → 操作列「更多」→ **重置密码**。
2. 输入新密码（Linux 用户名 `root`）；按控制台提示重启 ECS（通常需要）。
3. 等实例状态回到「运行中」。
4. Git Bash：

```bash
ssh -o PubkeyAuthentication=no root@1.95.183.6
```

输入刚设置的密码。

> 如果还提示 `Permission denied`：先用控制台 **CloudShell / VNC** 登录，确认 `/etc/ssh/sshd_config` 里 `PasswordAuthentication yes`，然后 `sudo systemctl restart ssh`。

### B. 新建密钥对并绑定（想继续用 key 登录）

1. 控制台 → 弹性云服务器 ECS → **密钥对** → 创建密钥对 → 命名 → 确定。
2. 浏览器会下载 `.pem`（**只给一次**，立刻保存）。
3. 在密钥对列表选中它 → **绑定** → 选择目标 ECS；或 ECS → 更多 → **绑定密钥对**。
4. 按提示重启 ECS。
5. 回到下面 §1，用新 `.pem` 登录。

> 旧的 `.pem` 丢了就是丢了；只能新建一把，不能从控制台“查看/下载”旧私钥。

### C. CloudShell / VNC 兜底

控制台 → ECS → 实例 → **远程登录** → CloudShell（浏览器终端）。它不需要本地 `.pem`；如果要密码，先走 A 的重置密码。VNC 是最后兜底。

> 如果 ECS 还没买：购买页的「登录凭证」直接选 **密码**，最省事；选「密钥对」就必须在创建时把 `.pem` 下载下来。

## 0. 先确认三件事（30 秒）

| # | 需要 | 在哪看（最短路径） |
|---|---|---|
| 1 | ECS 状态 = **运行中** | 控制台 → 服务列表 → 计算 → 弹性云服务器 ECS → 实例 |
| 2 | 有**弹性公网 IP（EIP）** | 实例列表的「弹性公网IP」列；为空就点实例 → 弹性公网IP → 绑定 |
| 3 | ECS 已绑定**密钥对**，且你有对应 `.pem` | 实例详情 → 基本信息 → 密钥对；为空就是没绑，见 §0.1 |

### 0.1 三个常见“缺件”怎么办

- **没有 EIP**：实例详情 → 弹性公网IP → 绑定新 EIP。没有 EIP，本机 SSH 一定连不上。
- **密钥对为空 / .pem 丢了**：
  - 控制台 → 弹性云服务器 ECS → 密钥对 → 创建密钥对（下载 `.pem`，只给一次）→ 绑定到该 ECS；
  - 或者 实例 → 更多 → 重置密码，改用密码 + SSH 登录。
  - 注意：ECS 创建后再绑密钥对，通常需要重启生效。
- **安全组没放行 22**：实例 → 安全组 → 入方向 → 添加规则：TCP 22，源 = 你的公网 IP。

## 1. 把 .pem 放到 `~/.ssh` 并修权限

Git Bash：

```bash
mkdir -p ~/.ssh
cp /c/Users/qwe13/Downloads/<KEY>.pem ~/.ssh/arbiter.pem
chmod 600 ~/.ssh/arbiter.pem
ls -l ~/.ssh/arbiter.pem
```

期望：`-rw-------`。

如果 Git Bash 的 ssh 仍报 `UNPROTECTED PRIVATE KEY FILE`，用 Windows ACL 再修一次：

```bash
icacls "$(cygpath -w ~/.ssh/arbiter.pem)" /inheritance:r
icacls "$(cygpath -w ~/.ssh/arbiter.pem)" /grant:r "$USERNAME:F"
```

## 2. 登录（最短命令）

```bash
ssh -o StrictHostKeyChecking=accept-new -i ~/.ssh/arbiter.pem root@1.95.183.6
```

第一次会问 `Are you sure you want to continue connecting?` → 输 `yes`。

成功标志：提示符变成 `root@<主机名>:~#`。

> 如果 `root` 被拒，再试一次 `ubuntu@1.95.183.6`（少数 Ubuntu 镜像）；但华为云官方文档写的是 root。

## 3. 登录后 30 秒自检

```bash
whoami          # root
hostname
uname -a
curl -s ifconfig.me   # 应显示 EIP
```

## 4. 配一个别名，之后只敲 `ssh arbiter-ecs`

编辑 `~/.ssh/config`（没有就新建）：

```text
Host arbiter-ecs
  HostName 1.95.183.6
  User root
  IdentityFile ~/.ssh/arbiter.pem
  StrictHostKeyChecking accept-new
  ServerAliveInterval 30
```

然后：

```bash
ssh arbiter-ecs
```

## 5. 报错对照表（按出现频率）

| 报错 | 真正原因 | 最短修复 |
|---|---|---|
| `Permission denied (publickey)` | 用户名不对 / ECS 没绑这个密钥 / 拿错 .pem | 先试 `root`，再试 `ubuntu`；核对实例详情的「密钥对」名字；`ssh -vvv` 看服务器是否接受 key |
| `UNPROTECTED PRIVATE KEY FILE` | .pem 权限太开 | §1 的 `chmod 600` + `icacls` |
| `Connection timed out` | 没 EIP / 安全组没放 22 / 实例没运行 | 查 EIP、安全组 22、实例状态 |
| `Connection refused` | 22 端口没服务（少见） | 用控制台 CloudShell/VNC 登录后 `systemctl status ssh` |
| `Host key verification failed` | 换过 EIP，旧 host key 缓存 | `ssh-keygen -R 1.95.183.6` 再连 |
| `Load key ... invalid format` | 拿成了 `.ppk` / 不是 PEM | 重新下载 `.pem`；PuTTY 的 `.ppk` 不能直接给 OpenSSH |
| `Too many authentication failures` | 本机太多 key 被依次尝试 | 加 `-o IdentitiesOnly=yes` |
| `No such file or directory` | 路径不对 | 用 `~/.ssh/arbiter.pem`，不要用 Windows 反斜杠路径 |

调试命令（看它到底卡在哪一步）：

```bash
ssh -vvv -o IdentitiesOnly=yes -i ~/.ssh/arbiter.pem root@1.95.183.6 2>&1 | tail -40
```

重点看三行：

- `Connecting to 1.95.183.6 port 22` → 网络/安全组
- `Server accepts key` → 密钥被接受
- `Permission denied (publickey)` → 用户名或绑定问题

## 6. 如果 SSH 就是不通：CloudShell 兜底

华为云控制台自带浏览器终端，**不需要本地 .pem、不需要配 SSH**：

1. 控制台 → 弹性云服务器 ECS → 实例 → 远程登录 → **CloudShell**
2. 如果要求密码：先在实例「更多 → 重置密码」设一个，再用 CloudShell 登录
3. 进去后直接跑 Docker 命令（`sudo apt-get ...`、`docker build/run`）

适合：只想把服务器跑起来、暂时不想折腾 SSH。
限制：浏览器会话；大批量文件上传不如 `scp` 方便。

VNC 登录是最后兜底（浏览器图形终端），但拷文件/长时间操作不如 SSH。

## 7. 从 Windows 传文件（scp）

把仓库打包上传（不依赖 GitHub 登录）：

```bash
cd D:/github/College_Competitions
tar --exclude=.git --exclude=.superpowers --exclude=docs/evidence --exclude=__pycache__ \
  -czf arbiter.tar.gz arbiter

scp -o StrictHostKeyChecking=accept-new -i ~/.ssh/arbiter.pem \
  arbiter.tar.gz root@1.95.183.6:/root/
```

服务器上：

```bash
cd /root && tar -xzf arbiter.tar.gz && cd arbiter
```

## 8. 一页命令

```bash
# Windows Git Bash
mkdir -p ~/.ssh
cp /c/Users/qwe13/Downloads/<KEY>.pem ~/.ssh/arbiter.pem
chmod 600 ~/.ssh/arbiter.pem
ssh -o StrictHostKeyChecking=accept-new -i ~/.ssh/arbiter.pem root@1.95.183.6

# 登录成功后
whoami
sudo apt-get update
sudo apt-get install -y docker.io
```

> 如果卡住，把 `ssh -vvv` 最后 30 行发我；我按报错直接定位，不用在控制台里折返。
