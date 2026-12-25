# Contexte de l'entreprise

Fiche écrite par l'équipe informatique. Elle décrit ce qui est normal ici. Elle ne liste pas tout.

- Domaine interne : `corp.local`. Sites et serveurs internes : `intranet.corp.local`, `deploy.corp.local`, `srv-apps.corp.local`, `sauvegarde.corp.local`, partage `\\corp.local\NETLOGON`, serveur `\\deploy01\apps`.
- Fournisseurs de mises à jour autorisés : `download.microsoft.com`, `updates.contoso.local`.
- Comptes d'administration : `CORP\adm_*`. Support : `CORP\helpdesk*`. Les autres comptes `CORP\` sont des employés.
- Sauvegarde : le compte `CORP\svc_backup` lance `C:\Program Files\Contoso Backup\agent.exe`. Les sauvegardes vont dans `D:\Backup\`, `D:\Sauvegardes\` et `E:\Sauvegardes\`.
- Déploiement : `C:\Windows\CCM\CcmExec.exe` avec le compte système, ou le compte `CORP\svc_deploy`.
- Contrôleurs de domaine : les administrateurs préparent un nouveau contrôleur avec une copie IFM dans `D:\IFM\` ou `E:\IFM\`, jamais ailleurs. La maintenance de la base NTDS (info, integrity, semantic database analysis, list all) ne copie rien.
- Logiciels installés : `C:\Program Files\` et `C:\Program Files (x86)\`. Plusieurs utilisent de petites pages HTA. Un employé ne peut pas écrire dans ces dossiers.
- Un employé peut écrire dans `C:\Users\`, `C:\ProgramData\` et `C:\Windows\Temp\`.
