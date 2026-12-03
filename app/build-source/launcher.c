typedef unsigned short W;
typedef unsigned long DWORD;
typedef long long PTR;
__declspec(dllimport) DWORD GetModuleFileNameW(void*,W*,DWORD);
__declspec(dllimport) DWORD GetEnvironmentVariableW(const W*,W*,DWORD);
__declspec(dllimport) DWORD GetFileAttributesW(const W*);
__declspec(dllimport) PTR ShellExecuteW(void*,const W*,const W*,const W*,const W*,int);
__declspec(dllimport) int MessageBoxW(void*,const W*,const W*,unsigned int);
__declspec(dllimport) void ExitProcess(unsigned int);
static W root[32768],html[32768],exe[32768],args[32768],profile[32768],env[32768];
static int len(const W*s){int n=0;while(s[n])n++;return n;}
static int append(W*d,const W*s){int i=len(d),j=0;while(s[j]&&i<32766)d[i++]=s[j++];d[i]=0;return !s[j];}
static int find(const W* e,const W* suffix){exe[0]=0; DWORD n=GetEnvironmentVariableW(e,exe,32768); if(!n||n>=32768)return 0;if(!append(exe,suffix))return 0;return GetFileAttributesW(exe)!=0xffffffffUL;}
void mainCRTStartup(void){
 DWORD n=GetModuleFileNameW(0,root,32768);if(!n||n>=16000)goto fail;int i=(int)n-1;while(i>=0&&root[i]!=L'\\')i--;if(i<0)goto fail;root[i]=0;
 append(html,root);append(html,L"\\studio.html");if(GetFileAttributesW(html)==0xffffffffUL){MessageBoxW(0,L"studio.html is missing. Extract the entire ZIP before starting.",L"PromptDock",16);ExitProcess(2);}
 if(!find(L"ProgramFiles(x86)",L"\\Microsoft\\Edge\\Application\\msedge.exe")&&!find(L"ProgramFiles",L"\\Microsoft\\Edge\\Application\\msedge.exe")&&!find(L"LOCALAPPDATA",L"\\Microsoft\\Edge\\Application\\msedge.exe")&&!find(L"ProgramFiles",L"\\Google\\Chrome\\Application\\chrome.exe")&&!find(L"ProgramFiles(x86)",L"\\Google\\Chrome\\Application\\chrome.exe")&&!find(L"LOCALAPPDATA",L"\\Google\\Chrome\\Application\\chrome.exe")){
 MessageBoxW(0,L"Edge or Chrome was not found. Opening the local studio in your default browser.",L"PromptDock",64);if(ShellExecuteW(0,L"open",html,0,root,1)>32)ExitProcess(0);goto fail;}
 append(args,L"--app=\"file:///");
 for(i=0;html[i];i++){W q[2]={html[i]==L'\\'?L'/':html[i],0};if(q[0]==L'#')append(args,L"%23");else if(q[0]==L'%')append(args,L"%25");else append(args,q);}
 append(args,L"\" --no-first-run --disable-default-apps");
 if(GetEnvironmentVariableW(L"LOCALAPPDATA",profile,32768)>0&&len(profile)<10000){append(profile,L"\\PromptDockStudio\\BrowserProfile");append(args,L" --user-data-dir=\"");append(args,profile);append(args,L"\"");}
 if(ShellExecuteW(0,L"open",exe,args,root,1)>32)ExitProcess(0);
 fail:MessageBoxW(0,L"Could not start PromptDock. Open studio.html manually in Edge or Chrome.",L"PromptDock",16);ExitProcess(1);
}
