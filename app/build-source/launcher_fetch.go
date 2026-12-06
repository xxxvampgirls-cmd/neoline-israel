package main
import("fmt";"io";"net/http";"net/url";"os";"regexp";"strconv";"time")
var apiPath=regexp.MustCompile("^/repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/releases$")
var assetPath=regexp.MustCompile("^/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/releases/download/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
func updateURL(u *url.URL,initial bool)bool{
 if u==nil||u.Scheme!="https"||u.User!=nil||(u.Port()!=""&&u.Port()!="443"){return false}
 switch u.Hostname(){case "api.github.com":return !initial||apiPath.MatchString(u.Path);case "github.com":return !initial||assetPath.MatchString(u.Path);case "release-assets.githubusercontent.com","objects.githubusercontent.com":return !initial;default:return false}
}
func nativeFetchMode()bool{
 if len(os.Args)<2||os.Args[1]!="--native-fetch"{return false}
 fail:=func(e any){fmt.Fprintln(os.Stderr,e);os.Exit(2)}
 if len(os.Args)!=5{fail("Invalid native fetch arguments")}
 u,e:=url.Parse(os.Args[2]);if e!=nil||!updateURL(u,true){fail("Untrusted update URL")}
 limit,e:=strconv.ParseInt(os.Args[3],10,64);if e!=nil||limit<1||limit>150*1024*1024{fail("Invalid limit")}
 if os.Args[4]!="json"&&os.Args[4]!="binary"{fail("Invalid format")}
 client:=http.Client{Timeout:180*time.Second,CheckRedirect:func(r *http.Request,via []*http.Request)error{if len(via)>=6||!updateURL(r.URL,false){return fmt.Errorf("Untrusted redirect")};return nil}}
 req,e:=http.NewRequest("GET",u.String(),nil);if e!=nil{fail(e)}
 req.Header.Set("User-Agent","PromptDock-Native-Updater/12");if os.Args[4]=="json"{req.Header.Set("Accept","application/json")}else{req.Header.Set("Accept","application/octet-stream")}
 res,e:=client.Do(req);if e!=nil{fail(e)};defer res.Body.Close()
 if res.StatusCode!=200||res.ContentLength>limit{fail(fmt.Sprintf("HTTP %d or response exceeds limit",res.StatusCode))}
 n,e:=io.Copy(os.Stdout,io.LimitReader(res.Body,limit+1));if e!=nil||n>limit{fail("Incomplete or oversized response")}
 return true
}
