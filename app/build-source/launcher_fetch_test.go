package main
import("net/url";"testing")
func TestUpdateURL(t *testing.T){
 for _,c:=range []struct{s string;initial,want bool}{
 {"https://api.github.com/repos/xxxvampgirls-cmd/neoline-israel/releases?per_page=20",true,true},
 {"https://github.com/xxxvampgirls-cmd/neoline-israel/releases/download/promptdock-cinema12-v12.0.5/promptdock-update.json",true,true},
 {"https://release-assets.githubusercontent.com/a?sig=x",false,true},
 {"https://release-assets.githubusercontent.com/a",true,false},
 {"http://api.github.com/repos/a/b/releases",true,false},
 {"https://api.github.com.evil.test/repos/a/b/releases",true,false},
 {"https://user:pass@api.github.com/repos/a/b/releases",true,false},
 {"https://api.github.com:444/repos/a/b/releases",true,false},
 {"https://github.com/other/path",true,false},
 }{u,e:=url.Parse(c.s);if e!=nil||updateURL(u,c.initial)!=c.want{t.Errorf("URL policy mismatch: %s",c.s)}}
}
