# 10. Booster IP Configuration

**User:** Anonymous  
**Created:** 10/4/2026 2:13:00  
**Updated:** 10/4/2026 2:44:41  
**Exported:** 10/7/2026 17:36:39  
**Link:** [https://chatgpt.com/g/g-p-6abebd0fc6548191bbaa23711c72e955-12-booster/c/6ac2189c-28a0-83e9-941b-a325b66f15eb](https://chatgpt.com/g/g-p-6abebd0fc6548191bbaa23711c72e955-12-booster/c/6ac2189c-28a0-83e9-941b-a325b66f15eb)  

## Prompt:
10/4/2026, 2:13:54 AM

I will connect the robot with ethernet cable directly.
how to know the booster t2's ip address

## Response:
10/4/2026, 2:13:59 AM · gpt-5-6-thinking

> **Searched 1 website**
>
> 
>
> Worked for 6s

For a direct Ethernet connection, the safest way is to **discover the T2’s address from your PC**, rather than assume a default IP.

Booster’s SDK communication is network-interface based, and public examples don’t give me a reliable, T2-specific factory IP I’d trust enough to tell you “this is definitely it.” ([GitHub](https://github.com/Autumnpoem/Booster-Robotics-SDK-Community?utm_source=chatgpt.com))

After connecting the Ethernet cable, run this in your WSL Ubuntu:

```bash
echo "===== NETWORK INTERFACES ====="
ip -br addr

echo
echo "===== ROUTES ====="
ip route

echo
echo "===== NEIGHBORS / ARP ====="
ip neigh
```

You are looking for something like:

```text
eth0             UP   192.168.10.10/24
```

and then:

```text
192.168.10.102 dev eth0 lladdr xx:xx:xx:xx:xx:xx REACHABLE
```

In that example:

- PC = `192.168.10.10`
- Robot = `192.168.10.102`

A Booster-related tutorial for another Booster platform uses exactly this kind of `192.168.10.x` setup and tests the robot at `192.168.10.102`, but I would treat that as a **candidate**, not proof that your T2 uses the same address. ([GitHub](https://github.com/Gavinw575/K1_Tutorial?utm_source=chatgpt.com))

So after connecting your T2, you can test:

```bash
ping -c 3 192.168.10.102
```

If it replies, then check:

```bash
ip neigh show 192.168.10.102
```

If your Ethernet interface has no `192.168.10.x` address, we should first determine whether the T2 uses DHCP or a static subnet.

For your **WinDevPC + WSL2 + Booster T2** setup, one important point: the physical Ethernet NIC belongs to Windows. WSL2 normally sits behind its own virtual/NAT network, so a direct robot Ethernet connection may require configuring Windows routing/networking before WSL can communicate with the T2 reliably. 

If you connect the cable now, send me the output of this **single block**:

```bash
echo "=== WSL IP ==="
ip -br addr

echo
echo "=== WSL ROUTES ==="
ip route

echo
echo "=== WSL NEIGHBORS ==="
ip neigh

echo
echo "=== WINDOWS IP CONFIG ==="
/mnt/c/Windows/System32/ipconfig.exe
```

I can tell you **which interface is the Booster Ethernet connection, its subnet, and how to find the T2 IP** from that output.

---

**Sources:**

- [GitHub - Autumnpoem/Booster-Robotics-SDK-Community · GitHub](https://github.com/Autumnpoem/Booster-Robotics-SDK-Community?utm_source=chatgpt.com)



---
Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)