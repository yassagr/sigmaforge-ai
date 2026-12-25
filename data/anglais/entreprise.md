# Company context

Sheet written by the IT team. It describes what is normal here. It does not list everything.

- Internal domain: `corp.local`. Internal sites and servers: `intranet.corp.local`, `deploy.corp.local`, `srv-apps.corp.local`, `sauvegarde.corp.local`, share `\\corp.local\NETLOGON`, server `\\deploy01\apps`.
- Allowed update vendors: `download.microsoft.com`, `updates.contoso.local`.
- Administration accounts: `CORP\adm_*`. Support: `CORP\helpdesk*`. The other `CORP\` accounts are employees.
- Backup: the account `CORP\svc_backup` runs `C:\Program Files\Contoso Backup\agent.exe`. Backups go to `D:\Backup\`, `D:\Sauvegardes\` and `E:\Sauvegardes\`.
- Deployment: `C:\Windows\CCM\CcmExec.exe` with the system account, or the account `CORP\svc_deploy`.
- Domain controllers: administrators prepare a new controller with an IFM copy in `D:\IFM\` or `E:\IFM\`, never elsewhere. Maintenance of the NTDS database (info, integrity, semantic database analysis, list all) copies nothing.
- Installed software: `C:\Program Files\` and `C:\Program Files (x86)\`. Several use small HTA pages. An employee cannot write to these folders.
- An employee can write to `C:\Users\`, `C:\ProgramData\` and `C:\Windows\Temp\`.
