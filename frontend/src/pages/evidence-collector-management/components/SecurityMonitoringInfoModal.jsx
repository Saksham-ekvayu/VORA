import { ModalHeader } from "@/components/custom/modal";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { COMPANY_EMAIL, COMPANY_FULL_NAME } from "@/config/appConfig";

export default function SecurityMonitoringInfoModal({ isOpen, onClose }) {
  const handleClose = () => {
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="p-0 overflow-hidden sm:max-w-2xl max-h-[80vh]">
        <ModalHeader
          icon="info"
          title="Evidence Collector Setup"
          description="Learn about the two-step security monitoring setup process."
        />

        <div className="overflow-y-auto max-h-[calc(80vh-8rem)] p-4 text-sm">
          <div className="flex flex-col gap-6">
            {/* Step 1 */}
            <div className="border-l-4 border-primary pl-4">
              <h3 className="font-semibold text-foreground mb-2 text-base">
                Step 1: Configure Monitoring Paths
              </h3>
              <p className="text-muted-foreground mb-3 text-xs">
                For each control, configure the path and source where evidence
                will be collected from. This tells the system where to look for
                compliance evidence.
              </p>
              <div className="bg-muted/50 rounded p-3 space-y-2">
                <p className="font-semibold text-foreground text-xs mb-1">
                  How to configure:
                </p>
                <ul className="list-disc list-inside space-y-1 text-muted-foreground text-xs">
                  <li>
                    Select a Section from the left panel (e.g., Organizational
                    Controls)
                  </li>
                  <li>
                    Select a Control from the second panel (e.g., Policies for
                    information security)
                  </li>
                  <li>
                    For each Deployment Point, enter:
                    <ul className="list-none ml-4 mt-1 space-y-1">
                      <li className="pl-2">
                        • <strong>Path:</strong> The file/folder path where
                        evidence is stored (e.g., C:/USER/VORA/docs)
                      </li>
                      <li className="pl-2">
                        • <strong>Source:</strong> The source location (e.g.,
                        local, aws, etc.)
                      </li>
                    </ul>
                  </li>
                  <li>
                    Click <strong>Save</strong> to save the configuration
                  </li>
                  <li>
                    Use <strong>Bulk Setup</strong> to apply the same path and
                    source to all deployment points at once
                  </li>
                </ul>
              </div>
            </div>

            {/* Step 2 */}
            <div className="border-l-4 border-primary pl-4">
              <h3 className="font-semibold text-foreground mb-2 text-base">
                Step 2: Send Agent Installation Email
              </h3>
              <p className="text-muted-foreground mb-3 text-xs">
                After configuring paths, send the agent installation email to
                users. The email contains the download link and installation
                instructions.
              </p>
              <div className="bg-muted/50 rounded p-3 space-y-2">
                <p className="font-semibold text-foreground text-xs mb-1">
                  How to send email:
                </p>
                <ul className="list-disc list-inside space-y-1 text-muted-foreground text-xs">
                  <li>
                    Scroll down to the <strong>Email History</strong> section
                  </li>
                  <li>
                    Click the <strong>Send Email</strong> button to open the
                    email modal
                  </li>
                  <li>
                    Choose one of two options:
                    <ul className="list-none ml-4 mt-1 space-y-1">
                      <li className="pl-2">
                        • <strong>Single Email:</strong> Send to one user by
                        entering their name and email
                      </li>
                      <li className="pl-2">
                        • <strong>Bulk Upload:</strong> Upload a CSV/Excel file
                        with multiple recipients
                      </li>
                    </ul>
                  </li>
                  <li>
                    Click <strong>Send Email</strong> to send the agent
                    installation link
                  </li>
                  <li>
                    The user will receive an email with the agent download link
                    and installation instructions
                  </li>
                  <li>
                    You can view the email history below to track sent emails
                  </li>
                </ul>
              </div>
            </div>

            {/* Step 3 */}
            <div className="border-l-4 border-primary pl-4">
              <h3 className="font-semibold text-foreground mb-2 text-base">
                Step 3: User Installs Security Agent
              </h3>
              <p className="text-muted-foreground mb-3 text-xs">
                After receiving the email, users will install the security agent
                on their system machines. The email contains the download link
                and step-by-step installation instructions.
              </p>
              <div className="bg-muted/50 rounded p-3 space-y-2">
                <p className="font-semibold text-foreground text-xs mb-1">
                  What happens after email is sent:
                </p>
                <ul className="list-disc list-inside space-y-1 text-muted-foreground text-xs">
                  <li>User receives an email with the agent download link</li>
                  <li>
                    Email contains installation instructions and system
                    requirements
                  </li>
                  <li>
                    User downloads and runs the installer as administrator
                  </li>
                  <li>
                    Agent starts collecting compliance evidence automatically
                  </li>
                  <li>
                    Evidence is sent to the monitoring system periodically
                  </li>
                  <li>
                    You can track device status in the monitoring dashboard
                  </li>
                </ul>
                <p className="text-xs text-muted-foreground mt-2">
                  The agent collects system configuration, security settings,
                  and compliance evidence without requiring any manual
                  intervention from the user after installation.
                </p>
              </div>
            </div>

            {/* What is collected */}
            <div className="border-l-4 border-primary pl-4">
              <h3 className="font-semibold text-foreground mb-2 text-base">
                What is collected (about once a day, sent to our monitoring
                system):
              </h3>
              <ul className="list-disc list-inside space-y-1 text-muted-foreground text-xs">
                <li>
                  Device: computer name, serial number, make and model, system
                  version, last restart
                </li>
                <li>
                  Protection: disk encryption, firewall, antivirus status and
                  detections, screen-lock and password policy, system update
                  status
                </li>
                <li>
                  Configuration: security settings, open network ports, which
                  TLS versions are enabled, clock synchronisation
                </li>
                <li>
                  Accounts: local user names, who has administrator rights, and
                  when each account last signed in
                </li>
                <li>
                  Software and USB: the list of installed programs, and the
                  model of any connected USB storage
                </li>
                <li>
                  Network: network adapter names, IP and MAC addresses, Wi-Fi
                  security type, DNS servers, whether a VPN is active
                </li>
                <li>
                  Security events (last 24 hours): failed sign-ins (with the
                  account name and source address), account lock-outs, new
                  accounts, and administrator-group changes
                </li>
              </ul>
            </div>

            {/* What is not collected */}
            <div className="border-l-4 border-primary pl-4">
              <h3 className="font-semibold text-foreground mb-2 text-base">
                What is not collected, and what this does not do:
              </h3>
              <p className="text-xs text-muted-foreground">
                it does not read your documents, emails, passwords, browsing
                history or screen. It does not record keystrokes. It does not
                turn on remote desktop or give anyone remote access to your
                computer, and it does not install anything else. The data is
                used to check compliance.
              </p>
            </div>

            {/* Footer */}
            <div className="text-muted-foreground text-xs space-y-1 pt-2">
              <p>
                Please complete this on each machine you'd like us to monitor.
              </p>
              <p>
                If you run into any issues, please reply to this email and we'll
                assist directly.
              </p>
              <p className="mt-2">Thank you,</p>
              <p>{COMPANY_FULL_NAME}</p>
              <a
                href={`mailto:${COMPANY_EMAIL}`}
                className="text-primary hover:underline hover:text-primary/80 transition-colors"
              >
                {COMPANY_EMAIL}
              </a>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
