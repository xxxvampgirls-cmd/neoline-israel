package main

import (
 "bytes"
 "context"
 "encoding/json"
 "errors"
 "fmt"
 "io"
 "net"
 "net/http"
 "os"
 "os/exec"
 "path/filepath"
 "strings"
 "syscall"
 "time"
 "unsafe"
)
type bridgeOwner struct { PID uint32; CommandLine, ExecutablePath, CreationDate string; Children int }
type bridgeInfo struct { OK bool; Root, Version string; PID uint32; Shutdown bool }
func occupied() bool { c,e:=net.DialTimeout("tcp","127.0.0.1:8796",700*time.Millisecond);if e==nil{c.Close();return true};return false }
func owner() (bridgeOwner,error) {
 var o bridgeOwner
 ctx,cancel:=context.WithTimeout(context.Background(),15*time.Second);defer cancel()
 script:="[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); $ErrorActionPreference='Stop'; $ids=@(Get-NetTCPConnection -LocalPort 8796 -State Listen | Select-Object -ExpandProperty OwningProcess -Unique); if($ids.Count -ne 1){throw 'Ambiguous owner'}; $p=Get-CimInstance Win32_Process -Filter ('ProcessId='+$ids[0]); if(!$p){throw 'No owner'}; $children=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$p.ProcessId)); [pscustomobject]@{PID=$p.ProcessId;CommandLine=$p.CommandLine;ExecutablePath=$p.ExecutablePath;CreationDate=[string]$p.CreationDate;Children=$children.Count}|ConvertTo-Json -Compress"
 cmd:=exec.CommandContext(ctx,filepath.Join(os.Getenv("SystemRoot"),"System32","WindowsPowerShell","v1.0","powershell.exe"),"-NoProfile","-NonInteractive","-Command",script)
 cmd.SysProcAttr=&syscall.SysProcAttr{HideWindow:true,CreationFlags:0x08000000}
 raw,e:=cmd.Output();if e!=nil{return o,errors.New("Не удалось определить владельца порта 8796. Процессы не остановлены.")}
 if e=json.Unmarshal(bytes.TrimSpace(raw),&o);e!=nil||o.PID==0||o.CreationDate==""{return o,errors.New("Не удалось подтвердить владельца порта.")}
 return o,nil
}
func argv(line string) []string {
 p,e:=syscall.UTF16PtrFromString(line);if e!=nil{return nil}
 var n int32
 a,_,_:=syscall.NewLazyDLL("shell32.dll").NewProc("CommandLineToArgvW").Call(uintptr(unsafe.Pointer(p)),uintptr(unsafe.Pointer(&n)))
 if a==0||n<1||n>32{return nil}
 defer syscall.NewLazyDLL("kernel32.dll").NewProc("LocalFree").Call(a)
 out:=[]string{}
 for _,v:=range unsafe.Slice((**uint16)(unsafe.Pointer(a)),int(n)){if v==nil{return nil};var units []uint16;for i:=0;i<32768;i++{c:=*(*uint16)(unsafe.Add(unsafe.Pointer(v),2*i));if c==0{break};units=append(units,c)};out=append(out,syscall.UTF16ToString(units))}
 return out
}
func knownBridge(o bridgeOwner) (string,error) {
 args:=argv(o.CommandLine);bad:=errors.New("Порт 8796 занят неизвестным процессом. PromptDock не будет его завершать.")
 if len(args)!=2||!filepath.IsAbs(args[1])||!strings.EqualFold(filepath.Base(args[1]),"freevideo_bridge.py")||!strings.EqualFold(filepath.Base(o.ExecutablePath),"python.exe")||!strings.EqualFold(filepath.Clean(args[0]),filepath.Clean(o.ExecutablePath)){return "",bad}
 root:=filepath.Dir(filepath.Clean(args[1]));if !exists(args[1])||!exists(filepath.Join(root,"PromptDock.exe")){return "",bad}
 raw,e:=os.ReadFile(filepath.Join(root,"studio-edition.json"));if e!=nil{return "",bad}
 var m struct{Edition,Version string};if json.Unmarshal(raw,&m)!=nil||m.Edition!="promptdock-cinema12"||m.Version==""{return "",bad}
 return root,nil
}
func bridgeRequest(token,path string,post bool,out any)error{
 if len(token)<24||len(token)>120{return errors.New("Нет подтверждённой сессии старого моста.")}
 client:=http.Client{Timeout:15*time.Second,Transport:&http.Transport{Proxy:nil},CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse}}
 method:="GET";var body io.Reader;if post{method="POST";body=strings.NewReader("{}")}
 req,e:=http.NewRequest(method,"http://127.0.0.1:8796"+path,body);if e!=nil{return e}
 req.Header.Set("Authorization","Bearer "+token);if post{req.Header.Set("Content-Type","application/json")}
 res,e:=client.Do(req);if e!=nil{return e};defer res.Body.Close()
 if res.StatusCode!=200{var d struct{Error string};_ = json.NewDecoder(io.LimitReader(res.Body,4096)).Decode(&d);return fmt.Errorf("Мост отказал в операции (HTTP %d): %s",res.StatusCode,d.Error)}
 return json.NewDecoder(io.LimitReader(res.Body,8<<20)).Decode(out)
}
func idleLegacy(token string,o bridgeOwner)error{
 if o.Children!=0{return errors.New("Старый мост имеет дочерние процессы. Завершите задачи и повторите запуск.")}
 for _,path:=range []string{"/direct/status","/3d/cinema/status"}{
  var d struct{State string};if e:=bridgeRequest(token,path,false,&d);e!=nil{return fmt.Errorf("Не удалось проверить активные задачи: %w",e)}
  switch d.State{case "idle","finished","error","cancelled":default:return errors.New("В старой версии есть активная задача или её статус неизвестен. Остановка отменена.")}
 }
 for _,port:=range []int{8188,8189,8190}{
  addr:=fmt.Sprintf("127.0.0.1:%d",port);c,e:=net.DialTimeout("tcp",addr,700*time.Millisecond)
  if e!=nil{if errors.Is(e,syscall.Errno(10061)){continue};return errors.New("Не удалось проверить очередь FreeVideo. Остановка отменена.")}
  c.Close();client:=http.Client{Timeout:3*time.Second,Transport:&http.Transport{Proxy:nil},CheckRedirect:func(*http.Request,[]*http.Request)error{return http.ErrUseLastResponse}}
  res,e:=client.Get("http://"+addr+"/queue");if e!=nil{return errors.New("Не удалось проверить очередь FreeVideo.")}
  var q struct{Running,Pending []json.RawMessage}
  var raw map[string]json.RawMessage
  e=json.NewDecoder(io.LimitReader(res.Body,8<<20)).Decode(&raw);res.Body.Close()
  if e!=nil||res.StatusCode!=200||json.Unmarshal(raw["queue_running"],&q.Running)!=nil||json.Unmarshal(raw["queue_pending"],&q.Pending)!=nil||q.Running==nil||q.Pending==nil{return errors.New("Состояние очереди FreeVideo неизвестно.")}
  if len(q.Running)+len(q.Pending)>0{return errors.New("Очередь FreeVideo не пуста. Остановка отменена.")}
 }
 return nil
}
func switchBridge(token string)error{
 o,e:=owner();if e!=nil{return e};root,e:=knownBridge(o);if e!=nil{return e}
 // Keep a handle to the exact process; never terminate by name or by a reused PID.
 h,e:=syscall.OpenProcess(0x00101000|0x0001,false,o.PID);if e!=nil{return errors.New("Нет разрешения управлять старым мостом.")}
 defer syscall.CloseHandle(h)
 same:=func()(bridgeOwner,error){n,e:=owner();if e!=nil||n.PID!=o.PID||n.CreationDate!=o.CreationDate||n.CommandLine!=o.CommandLine{return n,errors.New("Владелец порта изменился. Остановка отменена.")};return n,nil}
 if _,e=same();e!=nil{return e}
 var info bridgeInfo
 if e=bridgeRequest(token,"/launcher/ping",false,&info);e!=nil||!info.OK||!strings.EqualFold(filepath.Clean(info.Root),root)||(info.PID!=0&&info.PID!=o.PID){return errors.New("Не удалось подтвердить старый мост по локальному API. Ни один процесс не остановлен.")}
 if !info.Shutdown{if e=idleLegacy(token,o);e!=nil{return e}}
 mode:="Штатное завершение через API."
 if !info.Shutdown{mode="Старая версия не поддерживает штатную остановку. После повторной проверки будет завершён только её процесс Python. Закройте все окна старой версии и убедитесь, что сохранение, перевод и загрузки закончены."}
 if !ask(fmt.Sprintf("Обнаружен мост PromptDock %s\nПапка: %s\nPID: %d\n\n%s\n\nОстановить этот мост и запустить выбранную версию?",info.Version,root,o.PID,mode)){return errors.New("Запуск отменён. Старый мост оставлен работающим.")}
 n,e:=same();if e!=nil{return e}
 if info.Shutdown{
  var reply struct{OK bool};if e=bridgeRequest(token,"/launcher/shutdown",true,&reply);e!=nil{return e};if !reply.OK{return errors.New("Мост не подтвердил остановку.")}
 }else{
  if e=idleLegacy(token,n);e!=nil{return e}
  if n,e=same();e!=nil||n.Children!=0{return errors.New("Состояние старого моста изменилось. Остановка отменена.")}
  if e=syscall.TerminateProcess(h,0);e!=nil{return fmt.Errorf("Не удалось завершить подтверждённый старый мост: %w",e)}
 }
 if code,e:=syscall.WaitForSingleObject(h,20000);e!=nil||code!=0{return errors.New("Мост ещё завершает работу. Повторите запуск позже; принудительной остановки не было для нового моста.")}
 for i:=0;i<30;i++{if !occupied(){return nil};time.Sleep(200*time.Millisecond)}
 return errors.New("Порт 8796 всё ещё занят. Другие процессы не остановлены.")
}
