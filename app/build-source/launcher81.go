package main
import("crypto/rand";"encoding/base64";"encoding/json";"fmt";"net/http";"net";"net/url";"os";"os/exec";"path/filepath";"strings";"time";"syscall";"unsafe";"runtime")
func exists(p string)bool{f,e:=os.Stat(p);return e==nil&&!f.IsDir()}
func dialog(s string,flags uintptr) uintptr{p,_:=syscall.UTF16PtrFromString(s);t,_:=syscall.UTF16PtrFromString("PromptDock 3D Studio 12.0.10");v,_,_:=syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0,uintptr(unsafe.Pointer(p)),uintptr(unsafe.Pointer(t)),flags);return v}
func msg(s string){dialog(s,0x40)}
func ask(s string)bool{return dialog(s,0x124)==6}
func python(root string)(string,[]string){
 var candidates []string
 for d:='A';d<='Z';d++{base:=fmt.Sprintf("%c:\\",d);for _,r:=range []string{`FreeVideo (miniMAX)`,`FreeVideo`,`FreeVideo-engine`,`ComfyUI`,`AI\FreeVideo`}{for _,s:=range []string{`FreeVideo-engine\python\cpython-3.12.3-windows-x86_64-none\python.exe`,`python\cpython-3.12.3-windows-x86_64-none\python.exe`,`FreeVideo-engine\envs\unified\Scripts\python.exe`,`envs\unified\Scripts\python.exe`,`python_embeded\python.exe`,`python\python.exe`,`.venv\Scripts\python.exe`}{candidates=append(candidates,filepath.Join(base,r,s))}}}
 candidates=append([]string{filepath.Join(root,"python","python.exe"),filepath.Join(root,".venv","Scripts","python.exe")},candidates...)
 for _,p:=range candidates{if exists(p){return p,nil}}
 for _,p:=range []string{"py","python"}{if q,e:=exec.LookPath(p);e==nil{if p=="py"{return q,[]string{"-3"}};return q,nil}}
 return "",nil
}
func browser()string{for _,e:=range []string{"ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA"}{for _,p:=range []string{`Microsoft\Edge\Application\msedge.exe`,`Google\Chrome\Application\chrome.exe`}{q:=filepath.Join(os.Getenv(e),p);if exists(q){return q}}};return ""}
func ping(token,root string)bool{client:=http.Client{Timeout:800*time.Millisecond,Transport:&http.Transport{Proxy:nil},CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse}};r,_:=http.NewRequest("GET","http://127.0.0.1:8796/launcher/ping",nil);r.Header.Set("Authorization","Bearer "+token);res,err:=client.Do(r);if err!=nil{return false};defer res.Body.Close();var info struct{Root string `json:"root"`; Version string `json:"version"`};return res.StatusCode==200&&json.NewDecoder(res.Body).Decode(&info)==nil&&info.Version=="12.0.10"&&strings.EqualFold(filepath.Clean(info.Root),filepath.Clean(root))}
func main(){if nativeFetchMode(){return};release,e:=startupLock();if e!=nil{msg(e.Error());return};defer release();exe,e:=os.Executable();if e!=nil{return};root:=filepath.Dir(exe);html:=filepath.Join(root,"studio.html");if !exists(html){msg("Распакуйте полный архив: отсутствует studio.html.");return}; b:=browser();if b==""{msg("Для запуска необходим Edge или Chrome.");return};var bytes [32]byte;if _,err:=rand.Read(bytes[:]);err!=nil{msg("Не удалось создать безопасный токен сессии.");return};token:=base64.RawURLEncoding.EncodeToString(bytes[:]);ready:=false;previousToken:="";tokenPath:=filepath.Join(os.Getenv("LOCALAPPDATA"),"PromptDockCinema12","bridge-session.txt");if old,err:=os.ReadFile(tokenPath);err==nil&&len(old)>24&&len(old)<120{candidate:=strings.TrimSpace(string(old));previousToken=candidate;if ping(candidate,root){token=candidate;ready=true}};if !ready {if conn,err:=net.DialTimeout("tcp","127.0.0.1:8796",500*time.Millisecond);err==nil{conn.Close();if err:=switchBridge(previousToken);err!=nil{msg(err.Error());return}}};p,args:=python(root);if p!=""&&!ready {args=append(args,filepath.Join(root,"freevideo_bridge.py"));c:=exec.Command(p,args...);c.Dir=root;c.Env=append(os.Environ(),"PROMPTDOCK_BOOT_TOKEN="+token);c.SysProcAttr=&syscall.SysProcAttr{HideWindow:true,CreationFlags:0x08000000};log,_:=os.OpenFile(filepath.Join(root,"launcher.log"),os.O_CREATE|os.O_WRONLY|os.O_APPEND,0600);if log!=nil{c.Stdout=log;c.Stderr=log;defer log.Close()};if c.Start()==nil{go c.Wait();client:=http.Client{Timeout:600*time.Millisecond,Transport:&http.Transport{Proxy:nil},CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse}};for i:=0;i<60;i++{r,_:=http.NewRequest("GET","http://127.0.0.1:8796/launcher/ping",nil);r.Header.Set("Authorization","Bearer "+token);res,err:=client.Do(r);if err==nil{res.Body.Close();if res.StatusCode==200&&ping(token,root){ready=true;break}};time.Sleep(250*time.Millisecond)}}};u:=url.URL{Scheme:"file",Path:"/"+strings.ReplaceAll(html,"\\","/")};if ready{u.Fragment="pdboot="+token};profile:=filepath.Join(os.Getenv("LOCALAPPDATA"),"PromptDockCinema12","BrowserProfile");cmd:=exec.Command(b,"--app="+u.String(),"--no-first-run","--disable-default-apps","--user-data-dir="+profile);if err:=cmd.Start();err!=nil{msg(err.Error())};if !ready{msg("Студия открыта офлайн: локальный мост не запустился. Проверьте launcher.log в папке программы.")}}

func startupLock()(func(),error){
 runtime.LockOSThread()
 k:=syscall.NewLazyDLL("kernel32.dll")
 n,_:=syscall.UTF16PtrFromString("Local\\PromptDockCinema12Startup")
 h,_,e:=k.NewProc("CreateMutexW").Call(0,0,uintptr(unsafe.Pointer(n)))
 if h==0{runtime.UnlockOSThread();return nil,fmt.Errorf("Не удалось создать блокировку запуска: %v",e)}
 state,err:=syscall.WaitForSingleObject(syscall.Handle(h),0)
 if err!=nil||(state!=0&&state!=0x80){syscall.CloseHandle(syscall.Handle(h));runtime.UnlockOSThread();return nil,fmt.Errorf("Другой запуск PromptDock уже выполняется.")}
 return func(){k.NewProc("ReleaseMutex").Call(h);syscall.CloseHandle(syscall.Handle(h));runtime.UnlockOSThread()},nil
}
