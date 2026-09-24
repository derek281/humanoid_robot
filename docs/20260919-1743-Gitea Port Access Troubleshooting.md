# Gitea Port Access Troubleshooting

**User:** Anonymous  
**Created:** 9/19/2026 13:23:35  
**Updated:** 9/19/2026 13:41:08  
**Exported:** 9/19/2026 17:43:37  
**Link:** [https://chatgpt.com/c/6aae4686-e4ac-83ea-9ee0-2ce45c621841](https://chatgpt.com/c/6aae4686-e4ac-83ea-9ee0-2ce45c621841)  

## Prompt:
9/19/2026, 5:25:42 PM

I will use gitea in local. but some of IP address can join,
the others. can not search port test, can not find it.
how can i

## Response:
9/19/2026, 1:24:45 PM

Yes. If some local IP addresses can reach Gitea but others cannot even pass a port test, the problem is usually not Gitea itself. It is typically one of these:

1. Gitea is listening only on one interface/IP.
2. Firewall allows only one subnet.
3. The PCs are on different subnets/VLANs with no route between them.
4. Windows/WSL2/VM networking is blocking inbound traffic.
5. The router/switch has client isolation enabled.

For your local/offline Gitea setup, configure it to listen on **all interfaces**, then test the network layer before testing Git.

Assume your Gitea server is:

```text
Gitea server IP: 192.168.142.227
Gitea port:      3000
```

On the Gitea server, first check what address Gitea is listening on:

```bash
sudo ss -lntp | grep 3000
```

A good result is:

```text
LISTEN 0 4096 0.0.0.0:3000 0.0.0.0:*
```

or:

```text
LISTEN 0 4096 *:3000 *:*
```

A problematic result is:

```text
127.0.0.1:3000
```

because only the Gitea machine itself can access it.

Open your Gitea configuration:

```bash
sudo nano /etc/gitea/app.ini
```

Depending on your installation, it may instead be:

```bash
nano ~/gitea/custom/conf/app.ini
```

Set:

```ini
[server]
PROTOCOL = http
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
ROOT_URL = http://192.168.142.227:3000/
```

Then restart Gitea:

```bash
sudo systemctl restart gitea
sudo systemctl status gitea --no-pager
sudo ss -lntp | grep 3000
```

If you use Docker, make sure the port is published to all interfaces:

```bash
docker ps
```

You want something similar to:

```text
0.0.0.0:3000->3000/tcp
```

not:

```text
127.0.0.1:3000->3000/tcp
```

For Docker, start it for example with:

```bash
docker run -d \
  --name gitea \
  --restart unless-stopped \
  -p 3000:3000 \
  -p 2222:22 \
  gitea/gitea:latest
```

Then check:

```bash
docker port gitea
```

You should see:

```text
22/tcp -> 0.0.0.0:2222
3000/tcp -> 0.0.0.0:3000
```

Next, check the server firewall. On Ubuntu:

```bash
sudo ufw status verbose
```

For a completely local network, you can allow the whole LAN subnet:

```bash
sudo ufw allow from 192.168.142.0/24 to any port 3000 proto tcp
sudo ufw allow from 192.168.142.0/24 to any port 2222 proto tcp
sudo ufw reload
sudo ufw status numbered
```

If your clients are on several local subnets, for example:

```text
192.168.142.x
192.168.143.x
192.168.11.x
```

then allowing only:

```text
192.168.142.0/24
```

will not allow the others.

You would need appropriate rules, for example:

```bash
sudo ufw allow from 192.168.142.0/24 to any port 3000 proto tcp
sudo ufw allow from 192.168.143.0/24 to any port 3000 proto tcp
sudo ufw allow from 192.168.11.0/24 to any port 3000 proto tcp
```

Before touching Gitea further, test from a PC that **cannot connect**.

On Windows PowerShell:

```powershell
ipconfig

ping 192.168.142.227

Test-NetConnection 192.168.142.227 -Port 3000

Test-NetConnection 192.168.142.227 -Port 2222
```

The important result is:

```text
TcpTestSucceeded : True
```

If it says:

```text
TcpTestSucceeded : False
```

then test the route:

```powershell
tracert 192.168.142.227
```

Also:

```powershell
route print
```

Compare a working computer and a non-working computer.

For example, suppose:

```text
Gitea = 192.168.142.227/24

PC-A = 192.168.142.231/24   -> works
PC-B = 192.168.142.250/24   -> works
PC-C = 192.168.11.20/24     -> fails
```

That strongly suggests a **routing/VLAN problem**, because `192.168.11.x` and `192.168.142.x` are different networks.

You need a router or Layer-3 route between:

```text
192.168.11.0/24
        ↕
192.168.142.0/24
```

Check the Linux Gitea server routes:

```bash
ip addr
ip route
```

Typical output should contain:

```text
default via 192.168.142.1 dev eth0
192.168.142.0/24 dev eth0 proto kernel scope link src 192.168.142.227
```

If Gitea is inside **WSL2**, this becomes especially important. The network can look like:

```text
Other LAN PCs
      |
      v
Windows Host
192.168.142.227
      |
      v
WSL2
172.x.x.x
      |
      v
Gitea :3000
```

In ordinary NAT-mode WSL2, other LAN computers may not be able to directly access the WSL address.

Check inside WSL:

```bash
hostname -I
ip addr
sudo ss -lntp | grep 3000
```

If WSL shows something such as:

```text
172.25.64.15
```

while Windows is:

```text
192.168.142.227
```

then you have two different networking layers.

For a permanent local Gitea server, I recommend either:

```text
Option A
Physical Linux/VM
       ↓
bridged LAN NIC
       ↓
192.168.142.xxx
       ↓
Gitea
```

or, if using modern WSL2:

```text
Windows
   ↓
WSL2 mirrored networking
   ↓
Gitea 0.0.0.0:3000
```

rather than relying on WSL NAT port forwarding.

Also check the Windows firewall if Gitea/WSL/VM traffic passes through Windows. From elevated PowerShell:

```powershell
Get-NetConnectionProfile
```

Your trusted laboratory network should normally be:

```text
NetworkCategory : Private
```

To create inbound rules for Gitea:

```powershell
New-NetFirewallRule `
  -DisplayName "Gitea HTTP 3000" `
  -Direction Inbound `
  -Protocol TCP `
  -LocalPort 3000 `
  -Action Allow `
  -Profile Private

New-NetFirewallRule `
  -DisplayName "Gitea SSH 2222" `
  -Direction Inbound `
  -Protocol TCP `
  -LocalPort 2222 `
  -Action Allow `
  -Profile Private
```

Then verify:

```powershell
Get-NetFirewallRule -DisplayName "Gitea*"
```

There is another important check if Wi-Fi clients fail while Ethernet clients work. Your router/AP may have:

```text
AP Isolation
Client Isolation
Wireless Isolation
Guest Network Isolation
```

enabled.

For example:

```text
Gitea server ------ Ethernet ----- Router
                                    |
                     +--------------+-------------+
                     |                            |
                  PC-A Wi-Fi                   PC-B Wi-Fi
                    works                       fails
```

If PC-B is connected to a **Guest Wi-Fi**, it may have Internet access but be explicitly prohibited from reaching LAN devices.

Your troubleshooting order should therefore be:

```text
CLIENT
  |
  | 1. ping SERVER_IP
  v
NETWORK
  |
  | 2. Test-NetConnection SERVER_IP -Port 3000
  v
FIREWALL / ROUTING
  |
  | 3. ss -lntp | grep 3000
  v
GITEA
  |
  | 4. browser http://SERVER_IP:3000
  v
GIT
```

Do **not** start troubleshooting Git clone/push until this succeeds:

```powershell
Test-NetConnection 192.168.142.227 -Port 3000
```

with:

```text
TcpTestSucceeded : True
```

For your local development network, a clean architecture would be:

```text
                 LOCAL LAN
              192.168.142.0/24
                     |
        +------------+-------------+
        |            |             |
   WinDevPC       NanoPC T6    Jetson Orin NX
192.168.142.227       .251          .250
        |
        |
      Gitea
   0.0.0.0:3000
        |
        +---- HTTP Git :3000
        |
        +---- SSH Git  :2222
```

Then every machine should use the **same server LAN address**, for example:

```bash
git clone http://192.168.142.227:3000/member1/humanoid_robot.git
```

or SSH:

```bash
git clone ssh://git@192.168.142.227:2222/member1/humanoid_robot.git
```

The most useful next diagnostic is to run these on **one working PC and one failing PC** and compare them:

```powershell
ipconfig

ping 192.168.142.227

Test-NetConnection 192.168.142.227 -Port 3000

tracert 192.168.142.227

route print
```

And on the Gitea server:

```bash
ip addr
ip route
sudo ss -lntp | grep -E ':3000|:2222'
sudo ufw status verbose
```

If you paste those outputs, I can identify whether the failure is **Gitea binding, Windows firewall, Ubuntu firewall, WSL2, VM networking, subnet routing, or VLAN isolation**.

## Prompt:
9/19/2026, 5:26:26 PM

No I am not going to fix it, I can make it

## Response:
9/19/2026, 1:25:27 PM

Yes — you can intentionally configure Gitea so that **only specific IP addresses can connect**, while all other IPs cannot open the port or detect Gitea.

For example, suppose:

```text
Gitea server: 192.168.142.227
Gitea port:   3000

Allowed:
192.168.142.231
192.168.142.250
192.168.142.251

Everyone else:
BLOCKED
```

On Ubuntu, you can do this with UFW:

```bash
sudo ufw enable

# Remove any general rule that exposes Gitea
sudo ufw delete allow 3000/tcp 2>/dev/null || true

# Allow only selected computers
sudo ufw allow from 192.168.142.231 to any port 3000 proto tcp
sudo ufw allow from 192.168.142.250 to any port 3000 proto tcp
sudo ufw allow from 192.168.142.251 to any port 3000 proto tcp

# If using Gitea SSH on port 2222
sudo ufw allow from 192.168.142.231 to any port 2222 proto tcp
sudo ufw allow from 192.168.142.250 to any port 2222 proto tcp
sudo ufw allow from 192.168.142.251 to any port 2222 proto tcp

sudo ufw status numbered
```

Then an allowed PC gets:

```powershell
Test-NetConnection 192.168.142.227 -Port 3000
```

```text
TcpTestSucceeded : True
```

while another PC, for example `192.168.142.240`, gets:

```text
TcpTestSucceeded : False
```

That is probably the behavior you described.

For your local Gitea network, I would use this architecture:

```text
                 GITEA SERVER
               192.168.142.227
                     |
                 TCP 3000
                     |
          +----------+----------+
          |          |          |
        ALLOW      ALLOW      ALLOW
        .231       .250       .251
          |
          |
     all other IPs
         BLOCK
```

If you want stronger isolation, you can also make Gitea accessible to an entire selected subnet only:

```bash
sudo ufw allow from 192.168.142.0/24 to any port 3000 proto tcp
```

Or allow several separate networks:

```bash
sudo ufw allow from 192.168.142.0/24 to any port 3000 proto tcp
sudo ufw allow from 192.168.11.0/24 to any port 3000 proto tcp
```

For **maximum control**, use individual IP allowlisting rather than allowing the whole subnet. That gives you exactly what you want: selected machines can use Gitea; other machines cannot connect to its port.

## Prompt:
9/19/2026, 5:27:15 PM

I am use windows gitea

## Response:
9/19/2026, 1:26:16 PM

Yes. If Gitea is running directly on Windows, use **Windows Defender Firewall** to allow only selected client IP addresses.

Suppose:

```text
Gitea Windows server: 192.168.142.227
Gitea HTTP port:      3000

Allowed clients:
192.168.142.231
192.168.142.250
192.168.142.251
```

Open **PowerShell as Administrator** and run:

```powershell
# Remove/disable any broad inbound Gitea rule first if one exists
Get-NetFirewallRule |
Where-Object DisplayName -Like "*Gitea*" |
Format-Table DisplayName, Enabled, Direction, Action

# Create allow rule for only selected IP addresses
New-NetFirewallRule `
  -DisplayName "Gitea HTTP - Allowed PCs Only" `
  -Direction Inbound `
  -Action Allow `
  -Protocol TCP `
  -LocalPort 3000 `
  -RemoteAddress 192.168.142.231,192.168.142.250,192.168.142.251 `
  -Profile Private
```

If you also use Gitea SSH, for example port `2222`:

```powershell
New-NetFirewallRule `
  -DisplayName "Gitea SSH - Allowed PCs Only" `
  -Direction Inbound `
  -Action Allow `
  -Protocol TCP `
  -LocalPort 2222 `
  -RemoteAddress 192.168.142.231,192.168.142.250,192.168.142.251 `
  -Profile Private
```

The important part is that you must **not have another rule allowing port 3000 from everyone**. Check:

```powershell
Get-NetFirewallPortFilter |
Where-Object LocalPort -EQ 3000
```

And inspect associated rules:

```powershell
Get-NetFirewallRule -Direction Inbound -Enabled True |
Get-NetFirewallPortFilter |
Where-Object LocalPort -EQ 3000
```

You can also inspect all Gitea-related rules:

```powershell
Get-NetFirewallRule |
Where-Object DisplayName -Like "*Gitea*" |
Format-Table DisplayName,Enabled,Direction,Action
```

Then test from an allowed PC:

```powershell
Test-NetConnection 192.168.142.227 -Port 3000
```

Expected:

```text
TcpTestSucceeded : True
```

From a non-allowed PC:

```powershell
Test-NetConnection 192.168.142.227 -Port 3000
```

Expected:

```text
TcpTestSucceeded : False
```

Also make sure Gitea itself listens on the LAN interface. In `app.ini`, use:

```ini
[server]
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
ROOT_URL = http://192.168.142.227:3000/
```

Then restart Gitea.

For a Windows Gitea server, this gives you exactly the behavior you want:

```text
192.168.142.231  --> allowed
192.168.142.250  --> allowed
192.168.142.251  --> allowed

all other IPs   --> port 3000 blocked
```

If you want, I can give you one complete PowerShell script that configures the Windows Gitea firewall allowlist in one shot.

## Prompt:
9/19/2026, 5:29:49 PM

I am going to share the file to some of IP address, but the others can not see it how can?

## Response:
9/19/2026, 1:28:49 PM

Yes. On Windows, the clean way is to combine **Windows file sharing permissions** with **Windows Firewall rules**.

If you want only certain IP addresses to access a shared folder, and all other PCs to be unable to see/access it, do this:

1. Create a normal Windows shared folder, for example:
```text
D:\SharedProject
```

2. Share it:
Right-click the folder → **Properties** → **Sharing** → **Advanced Sharing** → check **Share this folder**.

3. Give access only to the Windows users you want under **Permissions**. This controls who can open the share after connecting.

4. Restrict SMB access by client IP in Windows Defender Firewall. Open **PowerShell as Administrator** and use, for example:

```powershell
# Example allowed client IPs
$AllowedIPs = @(
    "192.168.142.231",
    "192.168.142.250",
    "192.168.142.251"
)

# Disable broad inbound SMB rules if you do not need them
Get-NetFirewallRule -DisplayGroup "File and Printer Sharing" |
Where-Object {
    $_.Direction -eq "Inbound" -and
    $_.Enabled -eq "True"
} |
Disable-NetFirewallRule

# Allow SMB TCP 445 only from selected PCs
New-NetFirewallRule `
    -DisplayName "SMB Share - Allowed PCs Only" `
    -Direction Inbound `
    -Action Allow `
    -Protocol TCP `
    -LocalPort 445 `
    -RemoteAddress $AllowedIPs `
    -Profile Private
```

Then an allowed PC can open:

```text
\\192.168.142.227\SharedProject
```

while another PC that is not in the allowlist should fail to connect.

You can test from another Windows PC with:

```powershell
Test-NetConnection 192.168.142.227 -Port 445
```

Allowed PC:

```text
TcpTestSucceeded : True
```

Blocked PC:

```text
TcpTestSucceeded : False
```

If you want the other PCs to be unable even to browse the computer under **Network**, also disable broad discovery rules and only enable what you need. The important point is that Windows folder permissions alone do **not** hide the port by IP; the firewall rule is what blocks unwanted IPs before they reach the share.

For better security, I recommend using both controls together:

```text
IP allowlist
        +
Windows user/password permissions
        =
only approved PCs and approved users can access the folder
```

If you tell me your Windows server IP and the exact client IPs you want to allow, I can give you one complete PowerShell script for your setup.

## Prompt:
9/19/2026, 5:32:40 PM

then how to know which IP can connect my computert and gitea server

## Response:
9/19/2026, 1:31:43 PM

On your Windows computer, you can check both **which IPs are currently connected** and **which IPs are allowed by your firewall rules**.

For Gitea on port `3000`, open PowerShell as Administrator and run:

```powershell
# Current TCP connections to Gitea
Get-NetTCPConnection -LocalPort 3000 |
Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State

# Current SMB/file-share connections
Get-SmbSession |
Select-Object ClientComputerName,ClientUserName,NumOpens

# See allowed remote IPs for your custom Gitea firewall rule
Get-NetFirewallRule -DisplayName "Gitea HTTP - Allowed PCs Only" |
Get-NetFirewallAddressFilter |
Select-Object RemoteAddress

# See allowed remote IPs for your SMB sharing rule
Get-NetFirewallRule -DisplayName "SMB Share - Allowed PCs Only" |
Get-NetFirewallAddressFilter |
Select-Object RemoteAddress
```

If you want to see **all computers currently connected to your Windows machine**, use:

```powershell
Get-NetTCPConnection -State Established |
Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort |
Sort-Object RemoteAddress
```

For Gitea specifically, this is the most useful:

```powershell
Get-NetTCPConnection -LocalPort 3000 -State Established |
Select-Object RemoteAddress,RemotePort,State
```

Example:

```text
RemoteAddress      RemotePort  State
-------------      ----------  -----
192.168.142.231    53214       Established
192.168.142.250    49802       Established
```

That means those IPs are currently connected to Gitea.

You can also check Gitea's log for HTTP access. Depending on your Windows installation, look in the Gitea `log` folder and search for client IPs.

A useful combined command is:

```powershell
Write-Host "===== GITEA CURRENT CONNECTIONS ====="
Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue |
Select-Object RemoteAddress,RemotePort,State

Write-Host ""
Write-Host "===== SMB CURRENT CONNECTIONS ====="
Get-SmbSession -ErrorAction SilentlyContinue |
Select-Object ClientComputerName,ClientUserName,NumOpens

Write-Host ""
Write-Host "===== GITEA FIREWALL ALLOWLIST ====="
Get-NetFirewallRule -DisplayName "Gitea HTTP - Allowed PCs Only" -ErrorAction SilentlyContinue |
Get-NetFirewallAddressFilter |
Select-Object RemoteAddress

Write-Host ""
Write-Host "===== SMB FIREWALL ALLOWLIST ====="
Get-NetFirewallRule -DisplayName "SMB Share - Allowed PCs Only" -ErrorAction SilentlyContinue |
Get-NetFirewallAddressFilter |
Select-Object RemoteAddress
```

If you want, I can also give you a PowerShell script that shows three groups at once: **allowed IPs, currently connected IPs, and blocked connection attempts**.

## Prompt:
9/19/2026, 5:36:39 PM

how to install gitea and set configuratio, step by step, in more details

## Response:
9/19/2026, 1:35:38 PM

Since you’re using **Windows Gitea on a local/offline LAN**, I’ll give you a clean setup that includes installation, Windows service startup, local IP access, user/repository creation, and an IP allowlist so only selected PCs can reach it.

> **Searched 1 website**
>
> 
>
> **Searched 1 website**
>
> 
>
> Worked for 10s

Below is a clean Windows-native setup for a **local Gitea server on your LAN**, using SQLite, HTTP on port `3000`, optional built-in SSH on `2222`, automatic startup as a Windows service, and a Windows Firewall IP allowlist.

Gitea’s official Windows binary is appropriate for this; current docs identify `windows-4.0-amd64` as the usual build for modern 64-bit Windows. Gitea also requires Git to be installed. ([Gitea Documentation](https://docs.gitea.com/installation/install-from-binary/?utm_source=chatgpt.com))

## 1. Decide your network layout

I recommend giving the Gitea Windows PC a fixed LAN address.

Example:

```text
Gitea PC
IP address: 192.168.142.227
Subnet:     255.255.255.0
Gateway:    192.168.142.1

Gitea HTTP:
http://192.168.142.227:3000

Gitea SSH:
192.168.142.227:2222
```

And suppose only these PCs should access Gitea:

```text
192.168.142.231
192.168.142.250
192.168.142.251
```

All other addresses will later be blocked by Windows Firewall.

Check the server's current IP:

```powershell
ipconfig
```

Look under the Ethernet/Wi-Fi adapter for:

```text
IPv4 Address . . . . . : 192.168.142.227
```

For a permanent server, either configure a static Windows IPv4 address or reserve the address in your router/DHCP server.

---

# 2. Install Git for Windows

Gitea needs Git available on the machine. ([Gitea Documentation](https://docs.gitea.com/installation/install-from-binary/?utm_source=chatgpt.com))

After installing Git for Windows, open a new PowerShell window:

```powershell
git --version
```

You should get something similar to:

```text
git version 2.x.x.windows.x
```

Also check where Windows finds it:

```powershell
where.exe git
```

Usually:

```text
C:\Program Files\Git\cmd\git.exe
```

---

# 3. Download the Gitea Windows binary

From the official Gitea download/release page, select the current stable Windows AMD64 binary corresponding to:

```text
windows-4.0-amd64
```

The official documentation recommends that build for modern Windows x64 systems. ([Gitea Documentation](https://docs.gitea.com/installation/install-from-binary/?utm_source=chatgpt.com))

Create:

```text
C:\gitea
```

Then rename the downloaded executable to:

```text
C:\gitea\gitea.exe
```

Your initial layout should be:

```text
C:\
└── gitea\
    └── gitea.exe
```

---

# 4. Create the Gitea directories

Open **PowerShell as Administrator**:

```powershell
New-Item -ItemType Directory -Force -Path C:\gitea
New-Item -ItemType Directory -Force -Path C:\gitea\custom
New-Item -ItemType Directory -Force -Path C:\gitea\custom\conf
New-Item -ItemType Directory -Force -Path C:\gitea\data
New-Item -ItemType Directory -Force -Path C:\gitea\data\gitea-repositories
New-Item -ItemType Directory -Force -Path C:\gitea\log
```

You will have:

```text
C:\gitea
│
├── gitea.exe
├── custom
│   └── conf
│       └── app.ini
│
├── data
│   ├── gitea.db
│   └── gitea-repositories
│
└── log
```

The database file will be created later.

---

# 5. Check the Gitea binary

Run:

```powershell
cd C:\gitea

.\gitea.exe --version
```

Then:

```powershell
.\gitea.exe help
```

The Gitea CLI supports an explicit configuration path through `--config`, which is useful on Windows because it avoids ambiguity over which `app.ini` Gitea is loading. ([Gitea Documentation](https://docs.gitea.com/administration/command-line/?utm_source=chatgpt.com))

---

# 6. Start Gitea for the first time

Initially, let Gitea generate the installation configuration.

Run:

```powershell
cd C:\gitea

.\gitea.exe web
```

You should see Gitea start.

Do not close this PowerShell window yet.

Open your browser on the Gitea PC:

```text
http://localhost:3000
```

or:

```text
http://127.0.0.1:3000
```

Gitea uses port `3000` by default. ([Gitea Documentation](https://docs.gitea.com/administration/command-line/?utm_source=chatgpt.com))

---

# 7. Configure the Gitea web installer

You should now see the Gitea initial configuration screen.

For a small local/offline development server, use:

```text
Database Type:
SQLite3
```

For the database path use an absolute path:

```text
C:/gitea/data/gitea.db
```

Official Windows service guidance specifically recommends using an absolute SQLite database path. ([Gitea Documentation](https://docs.gitea.com/1.26/installation/windows-service/?utm_source=chatgpt.com))

Configure the repository root:

```text
C:/gitea/data/gitea-repositories
```

For the server/domain settings use:

```text
Server Domain:
192.168.142.227
```

SSH Server Port initially:

```text
2222
```

Gitea HTTP Listen Port:

```text
3000
```

Gitea Base URL:

```text
http://192.168.142.227:3000/
```

Log path:

```text
C:/gitea/log
```

---

# 8. Create your administrator account

In the installer, expand the administrator settings.

For example:

```text
Administrator Username:
member1
```

Use your own secure password.

You may leave email functionality unused if this server is completely offline.

Then click:

```text
Install Gitea
```

After installation, you should be redirected to something like:

```text
http://192.168.142.227:3000/
```

---

# 9. Stop the temporary Gitea instance

Return to the PowerShell window where Gitea is running and press:

```text
Ctrl+C
```

That stops only the Gitea process running in that terminal.

---

# 10. Locate app.ini

You should now have something similar to:

```text
C:\gitea\custom\conf\app.ini
```

Check:

```powershell
Test-Path C:\gitea\custom\conf\app.ini
```

Expected:

```text
True
```

Open it:

```powershell
notepad C:\gitea\custom\conf\app.ini
```

Gitea recommends putting persistent configuration changes in `custom/conf/app.ini`; changes require a full restart to take effect. ([Gitea Documentation](https://docs.gitea.com/administration/config-cheat-sheet/?utm_source=chatgpt.com))

---

# 11. Configure app.ini for LAN access

A useful starting configuration is:

```ini
APP_NAME = Humanoid Robot Gitea
RUN_MODE = prod

[database]
DB_TYPE = sqlite3
PATH = C:/gitea/data/gitea.db

[repository]
ROOT = C:/gitea/data/gitea-repositories

[server]
DOMAIN = 192.168.142.227
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
PROTOCOL = http
ROOT_URL = http://192.168.142.227:3000/

DISABLE_SSH = false
START_SSH_SERVER = true
SSH_DOMAIN = 192.168.142.227
SSH_PORT = 2222
SSH_LISTEN_HOST = 0.0.0.0
SSH_LISTEN_PORT = 2222

LFS_START_SERVER = true

[log]
MODE = file
LEVEL = info
ROOT_PATH = C:/gitea/log

[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = true
```

The current Gitea configuration documentation confirms that `START_SSH_SERVER` enables Gitea's built-in SSH server and that `SSH_LISTEN_HOST`, `SSH_PORT`, and `SSH_LISTEN_PORT` control its bind address and ports. ([Gitea Documentation](https://docs.gitea.com/administration/config-cheat-sheet/?utm_source=chatgpt.com))

### Important settings

This:

```ini
HTTP_ADDR = 0.0.0.0
```

means:

```text
Listen on all network interfaces.
```

That does **not** mean every computer will be permitted to access it. Windows Firewall will provide the IP restriction.

This:

```ini
REQUIRE_SIGNIN_VIEW = true
```

means anonymous visitors cannot browse your repositories/pages normally without authenticating.

And:

```ini
DISABLE_REGISTRATION = true
```

prevents random LAN users from creating their own accounts.

For a controlled laboratory Gitea installation, these are useful settings.

---

# 12. Test Gitea using the explicit configuration file

Run:

```powershell
cd C:\gitea

.\gitea.exe web --config "C:\gitea\custom\conf\app.ini"
```

Official Gitea Windows instructions use this same explicit `web --config ...` model. ([Gitea Documentation](https://docs.gitea.com/1.26/installation/windows-service/?utm_source=chatgpt.com))

Now open:

```text
http://localhost:3000
```

Then:

```text
http://192.168.142.227:3000
```

Both should work from the Gitea PC.

---

# 13. Verify Gitea is listening correctly

Open a second PowerShell window as Administrator:

```powershell
Get-NetTCPConnection -LocalPort 3000
```

You should see the listening service.

You can also use:

```powershell
netstat -ano | findstr :3000
```

Expected approximately:

```text
TCP    0.0.0.0:3000    0.0.0.0:0    LISTENING
```

For built-in SSH:

```powershell
netstat -ano | findstr :2222
```

Expected:

```text
TCP    0.0.0.0:2222    0.0.0.0:0    LISTENING
```

---

# 14. First test without restrictive firewall rules

From another approved Windows computer:

```powershell
Test-NetConnection 192.168.142.227 -Port 3000
```

You want:

```text
TcpTestSucceeded : True
```

Then:

```powershell
Test-NetConnection 192.168.142.227 -Port 2222
```

And browse to:

```text
http://192.168.142.227:3000
```

At this point verify basic networking before applying the IP allowlist.

---

# 15. Create the Windows Firewall IP allowlist

Now we restrict Gitea.

Example allowed clients:

```text
192.168.142.231
192.168.142.250
192.168.142.251
```

Open **PowerShell as Administrator**.

First inspect existing Gitea rules:

```powershell
Get-NetFirewallRule |
Where-Object DisplayName -Like "*Gitea*" |
Format-Table DisplayName,Enabled,Direction,Action
```

Also inspect any broad rules that may expose port `3000`.

Then create the HTTP rule:

```powershell
$AllowedGiteaIPs = @(
    "192.168.142.231",
    "192.168.142.250",
    "192.168.142.251"
)

New-NetFirewallRule `
    -DisplayName "Gitea HTTP - Approved PCs" `
    -Direction Inbound `
    -Action Allow `
    -Protocol TCP `
    -LocalPort 3000 `
    -RemoteAddress $AllowedGiteaIPs `
    -Profile Private
```

For SSH:

```powershell
New-NetFirewallRule `
    -DisplayName "Gitea SSH - Approved PCs" `
    -Direction Inbound `
    -Action Allow `
    -Protocol TCP `
    -LocalPort 2222 `
    -RemoteAddress $AllowedGiteaIPs `
    -Profile Private
```

Check them:

```powershell
Get-NetFirewallRule -DisplayName "Gitea HTTP - Approved PCs" |
Get-NetFirewallAddressFilter

Get-NetFirewallRule -DisplayName "Gitea SSH - Approved PCs" |
Get-NetFirewallAddressFilter
```

You should see the approved addresses.

Be careful not to retain another broad inbound rule that permits port `3000` or `2222` from `Any`, because such a rule could defeat the intended restriction.

---

# 16. Test an allowed client

On:

```text
192.168.142.231
```

run:

```powershell
Test-NetConnection 192.168.142.227 -Port 3000
```

Expected:

```text
TcpTestSucceeded : True
```

Browser:

```text
http://192.168.142.227:3000
```

should open.

---

# 17. Test a blocked client

Suppose another machine is:

```text
192.168.142.240
```

and is not on the allowlist.

Run there:

```powershell
Test-NetConnection 192.168.142.227 -Port 3000
```

You want it to fail.

Likewise:

```powershell
Test-NetConnection 192.168.142.227 -Port 2222
```

should fail.

Thus:

```text
                          Windows Gitea
                       192.168.142.227
                              |
                 +------------+------------+
                 |                         |
               :3000                     :2222
               HTTP                       SSH
                 |                         |
        Windows Defender Firewall allowlist
                 |
       +---------+---------+---------+
       |                   |         |
  192.168.142.231     .250        .251
       YES              YES         YES

  192.168.142.240                  NO
  192.168.142.100                  NO
  other PCs                        NO
```

---

# 18. Install Gitea as a Windows service

Once manual operation is confirmed, make Gitea start automatically.

First determine your computer name:

```powershell
$env:COMPUTERNAME
```

Suppose it returns:

```text
WINDEVPC
```

The official Windows-service guidance recommends setting `RUN_USER` to the machine account when running Gitea as the local system service, for example `WINDEVPC$`. ([Gitea Documentation](https://docs.gitea.com/1.26/installation/windows-service/?utm_source=chatgpt.com))

Therefore add near the top of:

```text
C:\gitea\custom\conf\app.ini
```

this:

```ini
RUN_USER = WINDEVPC$
```

Use **your actual computer name**, not `WINDEVPC`.

---

# 19. Create the Windows service

Make sure the manually started Gitea is stopped with `Ctrl+C`.

Then open **Command Prompt as Administrator** or PowerShell Administrator and run:

```powershell
sc.exe create gitea `
  start= auto `
  binPath= '"C:\gitea\gitea.exe" web --config "C:\gitea\custom\conf\app.ini"'
```

This follows Gitea's official Windows service setup model. ([Gitea Documentation](https://docs.gitea.com/1.26/installation/windows-service/?utm_source=chatgpt.com))

Check:

```powershell
sc.exe query gitea
```

Start it:

```powershell
sc.exe start gitea
```

Then:

```powershell
sc.exe query gitea
```

You want:

```text
STATE : 4 RUNNING
```

Gitea's docs also note that on systems where startup is slow, delayed automatic startup can be configured. ([Gitea Documentation](https://docs.gitea.com/1.26/installation/windows-service/?utm_source=chatgpt.com))

You can set:

```powershell
sc.exe config gitea start= delayed-auto
```

---

# 20. Verify automatic service startup

Check Services:

```powershell
services.msc
```

Find:

```text
gitea
```

It should show approximately:

```text
Status: Running
Startup Type: Automatic (Delayed Start)
```

You can also use:

```powershell
Get-Service gitea
```

Expected:

```text
Status   Name
------   ----
Running  gitea
```

---

# 21. Create users

Log into Gitea as administrator.

Go to:

```text
Site Administration
→ User Accounts
→ Create User Account
```

For example:

```text
member1
developer1
developer2
```

Since we set:

```ini
DISABLE_REGISTRATION = true
```

users cannot freely register themselves.

The administrator controls who gets an account.

---

# 22. Create your humanoid_robot repository

Inside Gitea:

```text
+
→ New Repository
```

Example:

```text
Repository Owner:
member1

Repository Name:
humanoid_robot

Visibility:
Private
```

For your project I strongly recommend:

```text
Private repository
```

rather than public.

Then Gitea will show URLs similar to:

```text
HTTP:
http://192.168.142.227:3000/member1/humanoid_robot.git
```

and with built-in SSH:

```text
ssh://git@192.168.142.227:2222/member1/humanoid_robot.git
```

---

# 23. Connect your existing local humanoid_robot Git repository

On WinDevPC:

```bash
cd ~/robot_project/humanoid_robot

git status

git remote -v
```

If you currently have no Gitea remote, add one:

```bash
git remote add gitea \
http://192.168.142.227:3000/member1/humanoid_robot.git
```

Check:

```bash
git remote -v
```

You may see:

```text
gitea  http://192.168.142.227:3000/member1/humanoid_robot.git (fetch)
gitea  http://192.168.142.227:3000/member1/humanoid_robot.git (push)
```

Push main:

```bash
git push -u gitea main
```

Push your dev branch:

```bash
git push -u gitea dev
```

Or push all branches:

```bash
git push gitea --all
```

Push tags:

```bash
git push gitea --tags
```

This does not change your offline/local Git workflow. You can still commit and merge completely locally; Gitea simply becomes your local central remote.

---

# 24. Clone from another approved PC

On an approved PC:

```bash
git clone \
http://192.168.142.227:3000/member1/humanoid_robot.git
```

Then:

```bash
cd humanoid_robot

git branch -a

git remote -v
```

A blocked machine should not even be able to reach:

```text
192.168.142.227:3000
```

if the firewall allowlist is configured correctly.

---

# 25. Optional: configure SSH authentication

On an approved developer machine:

```bash
ssh-keygen -t ed25519
```

Press Enter for the default path.

Usually:

```text
~/.ssh/id_ed25519
~/.ssh/id_ed25519.pub
```

Show the public key:

```bash
cat ~/.ssh/id_ed25519.pub
```

In Gitea:

```text
Profile
→ Settings
→ SSH / GPG Keys
→ Add Key
```

Paste the **public** key.

Never upload:

```text
id_ed25519
```

Only:

```text
id_ed25519.pub
```

Then test:

```bash
ssh -p 2222 git@192.168.142.227
```

For cloning:

```bash
git clone \
ssh://git@192.168.142.227:2222/member1/humanoid_robot.git
```

---

# 26. See who is currently connected to Gitea

On the Gitea Windows server:

```powershell
Get-NetTCPConnection -LocalPort 3000 -State Established |
Select-Object RemoteAddress,RemotePort,State
```

For SSH:

```powershell
Get-NetTCPConnection -LocalPort 2222 -State Established |
Select-Object RemoteAddress,RemotePort,State
```

Example:

```text
RemoteAddress      RemotePort State
-------------      ---------- -----
192.168.142.231    53571      Established
192.168.142.250    49211      Established
```

---

# 27. See which IPs are permitted

Run:

```powershell
Get-NetFirewallRule -DisplayName "Gitea HTTP - Approved PCs" |
Get-NetFirewallAddressFilter |
Select-Object -ExpandProperty RemoteAddress
```

You should get:

```text
192.168.142.231
192.168.142.250
192.168.142.251
```

And:

```powershell
Get-NetFirewallRule -DisplayName "Gitea SSH - Approved PCs" |
Get-NetFirewallAddressFilter |
Select-Object -ExpandProperty RemoteAddress
```

---

# 28. Add another approved computer later

Suppose you want:

```text
192.168.142.232
```

Instead of recreating everything manually, set the complete new list:

```powershell
$AllowedGiteaIPs = @(
    "192.168.142.231",
    "192.168.142.232",
    "192.168.142.250",
    "192.168.142.251"
)

Set-NetFirewallRule `
    -DisplayName "Gitea HTTP - Approved PCs" `
    -RemoteAddress $AllowedGiteaIPs

Set-NetFirewallRule `
    -DisplayName "Gitea SSH - Approved PCs" `
    -RemoteAddress $AllowedGiteaIPs
```

Verify:

```powershell
Get-NetFirewallRule -DisplayName "Gitea HTTP - Approved PCs" |
Get-NetFirewallAddressFilter
```

---

# 29. Remove an IP

For example remove `.250`:

```powershell
$AllowedGiteaIPs = @(
    "192.168.142.231",
    "192.168.142.232",
    "192.168.142.251"
)

Set-NetFirewallRule `
    -DisplayName "Gitea HTTP - Approved PCs" `
    -RemoteAddress $AllowedGiteaIPs

Set-NetFirewallRule `
    -DisplayName "Gitea SSH - Approved PCs" `
    -RemoteAddress $AllowedGiteaIPs
```

The removed client should immediately stop being able to create new connections.

---

# 30. Back up your Gitea server

At minimum, protect:

```text
C:\gitea\custom
C:\gitea\data
C:\gitea\log
```

The most important data are:

```text
C:\gitea\custom\conf\app.ini
C:\gitea\data\gitea.db
C:\gitea\data\gitea-repositories
```

Before a binary upgrade, Gitea recommends making a backup. ([Gitea Documentation](https://docs.gitea.com/installation/install-from-binary/?utm_source=chatgpt.com))

For a simple offline backup:

```powershell
Stop-Service gitea

$Date = Get-Date -Format "yyyy-MM-dd_HHmmss"

Compress-Archive `
    -Path C:\gitea\custom,C:\gitea\data `
    -DestinationPath "D:\GiteaBackup\gitea-$Date.zip"

Start-Service gitea
```

---

## Recommended final configuration for your project

For your humanoid-robot development workflow, I would use:

```text
WINDOWS GITEA SERVER
192.168.142.227

├── HTTP
│   └── TCP 3000
│
├── Built-in Git SSH
│   └── TCP 2222
│
├── SQLite
│   └── C:\gitea\data\gitea.db
│
├── Repositories
│   └── C:\gitea\data\gitea-repositories
│
├── Configuration
│   └── C:\gitea\custom\conf\app.ini
│
└── Windows Service
    └── Automatic startup

ACCESS CONTROL
├── 192.168.142.231     ALLOW
├── 192.168.142.250     ALLOW
├── 192.168.142.251     ALLOW
└── Other clients       BLOCK

GITEA
├── Anonymous browsing        OFF
├── Public registration       OFF
├── Repository                PRIVATE
├── Authentication            REQUIRED
└── Admin-created accounts    YES
```

This gives you a **fully local Gitea server that does not require Internet access during normal operation**, while still letting WinDevPC, NanoPC/Jetson or other selected machines use it as a normal Git remote. The official docs confirm Gitea can run directly from its Windows binary and be registered as an automatic Windows service using `sc.exe`. ([Gitea Documentation](https://docs.gitea.com/1.26/installation/windows-service/?utm_source=chatgpt.com))

For your particular project, I would also keep **development source access limited to WinDevPC/developer machines** and avoid giving runtime-only Jetson/NanoPC machines Git access unless you specifically need repository access on those targets.

---

**Sources:**

- [Installation from binary | Gitea Documentation](https://docs.gitea.com/installation/install-from-binary/?utm_source=chatgpt.com)

## Prompt:
9/19/2026, 5:40:23 PM

How can I connect from windevpc to nanopc via SSH

## Response:
9/19/2026, 1:39:24 PM

From WinDevPC to NanoPC T6, you need the NanoPC to run an SSH server and WinDevPC to have an SSH client.

On the NanoPC T6, install and start OpenSSH Server:

```bash
sudo apt update
sudo apt install -y openssh-server

sudo systemctl enable ssh
sudo systemctl start ssh
sudo systemctl status ssh
```

Check the NanoPC IP:

```bash
ip addr
```

or:

```bash
hostname -I
```

Suppose the NanoPC IP is:

```text
192.168.142.251
```

and the NanoPC username is:

```text
member1
```

Then from WinDevPC PowerShell:

```powershell
ssh member1@192.168.142.251
```

The first time, you may see:

```text
The authenticity of host '192.168.142.251' can't be established.
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Enter:

```text
yes
```

Then enter the NanoPC user's password.

After login, your prompt should change from something like:

```text
PS C:\Users\...
```

to:

```text
member1@nanopc-t6:~$
```

To verify SSH is listening on the NanoPC:

```bash
sudo ss -lntp | grep :22
```

You should see something similar to:

```text
LISTEN 0 128 0.0.0.0:22
```

From WinDevPC, test the port first:

```powershell
Test-NetConnection 192.168.142.251 -Port 22
```

You want:

```text
TcpTestSucceeded : True
```

For your setup, the normal connection would therefore be:

```powershell
ssh member1@192.168.142.251
```

If you want passwordless SSH, create a key on WinDevPC:

```powershell
ssh-keygen -t ed25519
```

Then copy the public key to the NanoPC. If `ssh-copy-id` is available:

```bash
ssh-copy-id member1@192.168.142.251
```

If you are using Windows PowerShell and `ssh-copy-id` is not available, use:

```powershell
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh member1@192.168.142.251 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys"
```

After that:

```powershell
ssh member1@192.168.142.251
```

should connect without asking for the NanoPC password.

For your project network, this is the basic path:

```text
WinDevPC
192.168.142.227
    |
    | SSH TCP/22
    v
NanoPC T6
192.168.142.251
```

If `Test-NetConnection ... -Port 22` fails, the problem is networking/firewall rather than SSH authentication.

## Prompt:
9/19/2026, 5:41:32 PM

tell me step by step, in more details

## Response:
9/19/2026, 1:40:34 PM

Below is a complete step-by-step procedure to connect from **WinDevPC** to **NanoPC T6** using SSH.

Assumptions:

```text
WinDevPC IP:   192.168.142.227
NanoPC T6 IP:  192.168.142.251
NanoPC user:   member1
SSH port:      22
```

## 1. On NanoPC T6, check the network

Open a terminal directly on NanoPC T6 and run:

```bash
hostname
hostname -I
ip addr
ip route
```

You want to confirm that NanoPC has the expected LAN address, for example:

```text
192.168.142.251
```

Check that NanoPC can reach WinDevPC:

```bash
ping -c 4 192.168.142.227
```

A normal result looks like:

```text
64 bytes from 192.168.142.227: icmp_seq=1 ttl=128 time=...
```

If ping fails, SSH may also fail because the basic network connection is not working.

## 2. Check whether OpenSSH Server is installed on NanoPC

Run:

```bash
dpkg -l | grep openssh-server
```

If installed, you should see something like:

```text
ii  openssh-server ...
```

You can also run:

```bash
which sshd
```

Expected:

```text
/usr/sbin/sshd
```

If `openssh-server` is not installed, install it:

```bash
sudo apt update
sudo apt install -y openssh-server
```

Because you sometimes work offline, if this NanoPC has no Internet, do not run `apt update` expecting online repositories to work. In that case, install `openssh-server` from your offline ARM64 Ubuntu package repository instead. 

## 3. Enable SSH service on NanoPC

Run:

```bash
sudo systemctl enable ssh
sudo systemctl start ssh
```

Then check:

```bash
sudo systemctl status ssh --no-pager
```

You want:

```text
Active: active (running)
```

You can also verify with:

```bash
systemctl is-enabled ssh
systemctl is-active ssh
```

Expected:

```text
enabled
active
```

This means SSH will automatically start whenever NanoPC boots.

## 4. Verify NanoPC is listening on TCP port 22

Run:

```bash
sudo ss -lntp | grep ':22'
```

A good result is similar to:

```text
LISTEN 0 128 0.0.0.0:22 0.0.0.0:*
LISTEN 0 128 [::]:22 [::]:*
```

This means SSH is listening on all network interfaces.

You can also use:

```bash
sudo ss -lntp | grep ssh
```

## 5. Check NanoPC firewall

Run:

```bash
sudo ufw status verbose
```

If UFW says:

```text
Status: inactive
```

then Ubuntu firewall is not blocking SSH.

If UFW is active, allow SSH:

```bash
sudo ufw allow 22/tcp
```

Or, since you want controlled access, allow only WinDevPC:

```bash
sudo ufw allow from 192.168.142.227 to any port 22 proto tcp
```

Then check:

```bash
sudo ufw status numbered
```

You should see something similar to:

```text
22/tcp ALLOW IN 192.168.142.227
```

This is safer than exposing SSH to the entire LAN.

## 6. Confirm the NanoPC username

On NanoPC:

```bash
whoami
```

Expected:

```text
member1
```

Also:

```bash
getent passwd member1
```

You should see something similar to:

```text
member1:x:1000:1000:member1:/home/member1:/bin/bash
```

The important parts are:

```text
username: member1
home:     /home/member1
shell:    /bin/bash
```

## 7. Make sure the user has a password

Password login requires the `member1` account to have a password.

You can set/change it on NanoPC with:

```bash
sudo passwd member1
```

Enter the new password twice.

Do not use the root account for normal SSH administration.

## 8. Check SSH server configuration

Open:

```bash
sudo nano /etc/ssh/sshd_config
```

For the initial setup, make sure these settings are reasonable:

```text
Port 22
PermitRootLogin no
PasswordAuthentication yes
PubkeyAuthentication yes
```

If the lines begin with `#`, SSH may be using defaults. You do not necessarily need to uncomment everything.

After editing, validate the configuration before restarting:

```bash
sudo sshd -t
```

If this command prints nothing, the configuration syntax is valid.

Then restart SSH:

```bash
sudo systemctl restart ssh
```

Check again:

```bash
sudo systemctl status ssh --no-pager
```

## 9. On WinDevPC, check that Windows has the SSH client

Open PowerShell and run:

```powershell
ssh -V
```

Expected something like:

```text
OpenSSH_for_Windows_...
```

Also:

```powershell
Get-Command ssh
```

Usually the executable is:

```text
C:\Windows\System32\OpenSSH\ssh.exe
```

If `ssh` is available, continue.

## 10. Check WinDevPC IP

In PowerShell:

```powershell
ipconfig
```

Confirm WinDevPC is on the expected LAN.

For example:

```text
IPv4 Address . . . . . . . . . . : 192.168.142.227
Subnet Mask  . . . . . . . . . . : 255.255.255.0
```

With NanoPC:

```text
192.168.142.251/24
```

both machines are in:

```text
192.168.142.0/24
```

which is ideal.

## 11. Test NanoPC from WinDevPC

First ping:

```powershell
ping 192.168.142.251
```

Then test SSH port directly:

```powershell
Test-NetConnection 192.168.142.251 -Port 22
```

You want:

```text
TcpTestSucceeded : True
```

This is the most important networking test.

If it is `False`, do not troubleshoot SSH passwords yet. The connection is not reaching the SSH service.

## 12. Make the first SSH connection

From WinDevPC PowerShell:

```powershell
ssh member1@192.168.142.251
```

The first connection may display:

```text
The authenticity of host '192.168.142.251' can't be established.
ED25519 key fingerprint is SHA256:...
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

Type:

```text
yes
```

Then enter NanoPC's `member1` password.

Note: when entering an SSH password, nothing is displayed on the screen. That is normal.

If successful, the prompt changes to something like:

```text
member1@nanopc-t6:~$
```

You are now controlling NanoPC from WinDevPC.

## 13. Verify that you are actually on NanoPC

After SSH login:

```bash
hostname
whoami
hostname -I
pwd
```

Expected approximately:

```text
nanopc-t6
member1
192.168.142.251
/home/member1
```

Then exit:

```bash
exit
```

You will return to Windows PowerShell.

## 14. Create an SSH key on WinDevPC

Password login is useful initially, but for development I recommend SSH key authentication.

In WinDevPC PowerShell:

```powershell
ssh-keygen -t ed25519 -C "WinDevPC-to-NanoPC"
```

You'll see:

```text
Enter file in which to save the key:
```

Press Enter to use the default:

```text
C:\Users\<WindowsUser>\.ssh\id_ed25519
```

It creates:

```text
id_ed25519
id_ed25519.pub
```

Important:

```text
id_ed25519      = PRIVATE KEY
id_ed25519.pub  = PUBLIC KEY
```

Never copy or share the private key.

## 15. Check your public key

In PowerShell:

```powershell
Get-Content $env:USERPROFILE\.ssh\id_ed25519.pub
```

It will look like:

```text
ssh-ed25519 AAAAC3... WinDevPC-to-NanoPC
```

## 16. Copy the public key to NanoPC

From Windows PowerShell:

```powershell
Get-Content $env:USERPROFILE\.ssh\id_ed25519.pub |
ssh member1@192.168.142.251 "mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; chmod 700 ~/.ssh; chmod 600 ~/.ssh/authorized_keys"
```

It will ask for the NanoPC password one more time.

This command creates:

```text
/home/member1/.ssh
```

and puts the WinDevPC public key into:

```text
/home/member1/.ssh/authorized_keys
```

## 17. Verify SSH file permissions on NanoPC

Connect:

```powershell
ssh member1@192.168.142.251
```

Then check:

```bash
ls -ld ~/.ssh
ls -l ~/.ssh/authorized_keys
```

You want approximately:

```text
drwx------ ... .ssh
-rw------- ... authorized_keys
```

That corresponds to:

```text
~/.ssh                     700
~/.ssh/authorized_keys     600
```

## 18. Test passwordless login

Exit:

```bash
exit
```

Then reconnect:

```powershell
ssh member1@192.168.142.251
```

If everything is configured correctly, SSH should authenticate using the key.

If you added a passphrase to the private key, Windows may still ask for the key's passphrase. That is different from the NanoPC login password.

## 19. Create an SSH configuration alias on WinDevPC

This makes connection much easier.

Create/edit:

```powershell
notepad $env:USERPROFILE\.ssh\config
```

Add:

```text
Host nanopc
    HostName 192.168.142.251
    User member1
    Port 22
    IdentityFile ~/.ssh/id_ed25519
```

Save it.

Now instead of:

```powershell
ssh member1@192.168.142.251
```

you can simply use:

```powershell
ssh nanopc
```

This is particularly convenient with VS Code.

## 20. Copy files from WinDevPC to NanoPC

Using SCP:

```powershell
scp C:\path\to\file.txt member1@192.168.142.251:/home/member1/
```

With the SSH alias:

```powershell
scp C:\path\to\file.txt nanopc:/home/member1/
```

Copy a whole directory:

```powershell
scp -r C:\path\to\folder nanopc:/home/member1/
```

## 21. Copy files from NanoPC to WinDevPC

From WinDevPC:

```powershell
scp nanopc:/home/member1/test.txt C:\Users\$env:USERNAME\Downloads\
```

For a directory:

```powershell
scp -r nanopc:/home/member1/results C:\Users\$env:USERNAME\Downloads\
```

## 22. Use SFTP if needed

From PowerShell:

```powershell
sftp nanopc
```

Then commands include:

```text
ls
pwd
cd
lcd
get
put
exit
```

## 23. Connect through VS Code

If you use Windows VS Code, install the Remote - SSH extension.

Then use:

```text
Ctrl+Shift+P
```

Select:

```text
Remote-SSH: Connect to Host...
```

Choose:

```text
nanopc
```

because we created this SSH config entry:

```text
Host nanopc
```

Then VS Code can open files on NanoPC over SSH.

Since your current development policy is that WinDevPC is the development machine and NanoPC is runtime-only, I would use SSH mainly for deployment, configuration, service control, log collection, and runtime validation rather than editing source directly on NanoPC. 

## 24. Recommended SSH restriction for your architecture

Since only WinDevPC needs to administer NanoPC, on NanoPC you can restrict SSH to WinDevPC's IP.

If UFW is currently inactive and you want to enable it, first add the SSH allow rule before enabling UFW:

```bash
sudo ufw allow from 192.168.142.227 to any port 22 proto tcp
sudo ufw enable
sudo ufw status numbered
```

Then:

```text
WinDevPC 192.168.142.227
          |
          | TCP/22 ALLOWED
          v
NanoPC T6 192.168.142.251
```

Other LAN clients will not be allowed to initiate SSH connections through that firewall rule.

## 25. Useful NanoPC SSH diagnostic command

If SSH ever stops working, run directly on NanoPC:

```bash
echo "===== HOST ====="
hostname
hostname -I

echo
echo "===== SSH SERVICE ====="
systemctl is-enabled ssh
systemctl is-active ssh
sudo systemctl status ssh --no-pager

echo
echo "===== LISTEN PORT ====="
sudo ss -lntp | grep ':22'

echo
echo "===== FIREWALL ====="
sudo ufw status verbose

echo
echo "===== NETWORK ====="
ip addr
ip route

echo
echo "===== USER ====="
whoami
getent passwd member1
```

From WinDevPC:

```powershell
Write-Host "===== PING ====="
ping 192.168.142.251

Write-Host "`n===== SSH PORT ====="
Test-NetConnection 192.168.142.251 -Port 22

Write-Host "`n===== SSH DEBUG ====="
ssh -vvv member1@192.168.142.251
```

The `-vvv` option gives detailed SSH debugging information if authentication fails.

### Final normal workflow

Once configured, your daily use can be as simple as:

```powershell
ssh nanopc
```

To send a runtime artifact:

```powershell
scp .\your_binary nanopc:/home/member1/
```

To execute something remotely without entering an interactive session:

```powershell
ssh nanopc "hostname && uptime"
```

And for your ROS 2 NanoPC:

```powershell
ssh nanopc "bash -lc 'source /opt/ros/humble/setup.bash && export ROS_DOMAIN_ID=20 && ros2 node list'"
```

That gives you secure direct administration from WinDevPC to NanoPC over your local LAN.



---
Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)