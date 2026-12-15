// AuditPilot Windows x64 launcher. Copyright 2026. MIT license.
package main

import (
    "archive/zip"
    "bytes"
    _ "embed"
    "fmt"
    "io"
    "os"
    "os/exec"
    "path/filepath"
    "strings"
    "syscall"
    "unsafe"
)

//go:embed payload.zip
var payload []byte

var buildID string

func alert(message string) {
    title, _ := syscall.UTF16PtrFromString("AuditPilot")
    text, _ := syscall.UTF16PtrFromString(message)
    syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(text)), uintptr(unsafe.Pointer(title)), 0x10)
}

func extract(destination string) error {
    archive, err := zip.NewReader(bytes.NewReader(payload), int64(len(payload)))
    if err != nil { return err }
    for _, entry := range archive.File {
        target := filepath.Join(destination, filepath.FromSlash(entry.Name))
        rel, err := filepath.Rel(destination, target)
        if err != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(os.PathSeparator)) || filepath.IsAbs(rel) {return fmt.Errorf("invalid archive path")}
        if entry.Mode()&os.ModeSymlink != 0 {return fmt.Errorf("archive symlinks are not permitted")}
        if entry.FileInfo().IsDir() {if err := os.MkdirAll(target,0755);err != nil{return err};continue}
        if err := os.MkdirAll(filepath.Dir(target),0755);err != nil{return err}
        input,err := entry.Open();if err != nil{return err}
        output,err := os.OpenFile(target,os.O_CREATE|os.O_TRUNC|os.O_WRONLY,0644)
        if err != nil{input.Close();return err}
        _,copyError := io.Copy(output,input);closeError:=output.Close();input.Close()
        if copyError!=nil{return copyError};if closeError!=nil{return closeError}
    }
    return os.WriteFile(filepath.Join(destination,".ready"),[]byte(buildID),0644)
}

func main() {
    root:=os.Getenv("LOCALAPPDATA")
    if root=="" {root,_=os.UserCacheDir()}
    root=filepath.Join(root,"AuditPilot")
    if err:=os.MkdirAll(root,0755);err!=nil{alert("Cannot create the application folder: "+err.Error());return}
    destination:=filepath.Join(root,"app-"+buildID)
    if _,err:=os.Stat(filepath.Join(destination,".ready"));err!=nil{
        temp,err:=os.MkdirTemp(root,"extract-");if err!=nil{alert(err.Error());return}
        if err=extract(temp);err!=nil{os.RemoveAll(temp);alert("Application extraction failed. Ensure at least 4 GB of free disk space.\n"+err.Error());return}
        if err=os.Rename(temp,destination);err!=nil{
            os.RemoveAll(temp)
            if _,e:=os.Stat(filepath.Join(destination,".ready"));e!=nil{alert("Could not prepare application files: "+err.Error());return}
        }
    }
    python:=filepath.Join(destination,"runtime","pythonw.exe")
    script:=filepath.Join(destination,"app","gui.py")
    if _,err:=os.Stat(python);err!=nil{alert("Python runtime is missing. Remove the app-"+buildID+" folder under LocalAppData\\AuditPilot and reopen this EXE.");return}
    cmd:=exec.Command(python,script)
    cmd.Dir=destination
    cmd.Env=append(os.Environ(),"PYTHONUTF8=1","PYTHONIOENCODING=utf-8","QT_PLUGIN_PATH="+filepath.Join(destination,"runtime","Lib","site-packages","PySide6","plugins"))
    cmd.SysProcAttr=&syscall.SysProcAttr{HideWindow:true}
    log,err:=os.OpenFile(filepath.Join(root,"launch.log"),os.O_CREATE|os.O_WRONLY|os.O_TRUNC,0600)
    if err==nil{cmd.Stdout=log;cmd.Stderr=log;defer log.Close()}
    if err:=cmd.Run();err!=nil{alert("AuditPilot could not complete startup. Details are in LocalAppData\\AuditPilot\\launch.log.\n"+err.Error())}
}
