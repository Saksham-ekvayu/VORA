Subject: Action Required — One-Time Security Agent Setup

Plain-text copy of `client-email-template.html`, which is the version the server actually sends
(`{{downloadUrl}}` is filled in from the `AGENT_DOWNLOAD_URL` setting). Keep the two in sync.

---

Hi [Client Name],

As part of your security compliance monitoring, we need to register your Windows machine(s) so we can check their security configuration against our compliance standard (ISO/IEC 27001) on an ongoing basis.

This is a **one-time, 2-minute step** — nothing further will be required after this.

**Steps (just like installing any regular software):**

1. Click this link to download the installer: [Download Security Agent]({{downloadUrl}})
2. Open your **Downloads** folder, **right-click** the downloaded file and choose **Run as administrator**
3. If Windows asks "Do you want to allow this app to make changes?", click **Yes**
4. Wait for the window to finish and close on its own

If you aren't an administrator on this computer, please forward this email to your IT team so they can run the installer for you. Without administrator rights some checks can't be read and will be reported as "unknown".

That's it — no further action is needed.

**What is collected** (about once a day, sent to our monitoring system):

- **Device:** computer name, serial number, make and model, Windows version, last restart
- **Protection:** disk encryption, firewall, antivirus status and detections, screen-lock and password policy, Windows Update status
- **Configuration:** security settings, open network ports, which TLS versions are enabled, clock synchronisation
- **Accounts:** local user names, who has administrator rights, and when each account last signed in
- **Software and USB:** the list of installed programs, and the model of any connected USB storage
- **Network:** network adapter names, IP and MAC addresses, Wi-Fi security type, DNS servers, whether a VPN is active
- **Security events (last 24 hours):** failed sign-ins (with the account name and source address), account lock-outs, new accounts, and administrator-group changes

**What is not collected, and what this does not do:** it does not read your documents, emails, passwords, browsing history or screen. It does not record keystrokes. It does not turn on remote desktop or give anyone remote access to your computer, and it does not install anything else. The data is used to check compliance.

Please complete this on each machine you'd like us to monitor. If you run into any issues, please reply to this email and we'll assist directly.

Thank you,
[Sender name - the logged-in user, filled in automatically]
[Company name - the organisation's name, filled in automatically]
