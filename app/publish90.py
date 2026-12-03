"""Optional first publication of this reviewed package to the isolated public branch."""
import shutil, subprocess, tempfile
from pathlib import Path
import updater82
REPO='https://github.com/xxxvampgirls-cmd/neoline-israel.git'
BRANCH='promptdock-cinema12'

def run(*args,cwd=None):
    return subprocess.run(args,cwd=cwd,check=True)

def main():
    if not shutil.which('git'):raise SystemExit('Git не найден. Установите Git for Windows.')
    print('Публикация файлов программы в публичную ветку promptdock-cinema12. Не main.\nПроверьте в Cloudflare, что preview deployments для promptdock-cinema12 отключены.\nЛичные проекты, модели, токены и локальная SQLite-база не включаются.\nGit должен быть авторизован для записи в NEOLINE.')
    if input('Для продолжения введите PUBLISH: ').strip()!='PUBLISH':return
    with tempfile.TemporaryDirectory(prefix='promptdock-publish-') as d:
        target=Path(d)/'repo';run('git','clone','--single-branch','--branch',BRANCH,REPO,str(target))
        files=[]
        for p in sorted(updater82.ROOT.rglob('*')):
            if not p.is_file() or p.is_symlink():continue
            rel=p.relative_to(updater82.ROOT).as_posix()
            if not updater82.allowed(rel):continue
            dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);files.append(rel)
        workflow=target/'.github/workflows/promptdock-release.yml';workflow.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(updater82.ROOT/'build-source/publish-release.yml',workflow);files.append('.github/workflows/promptdock-release.yml')
        # No force pushes, no changes to any other branch.
        run('git','add','--',*files,cwd=target)
        run('git','diff','--cached','--stat',cwd=target)
        if input('Проверили список файлов? Введите PUSH: ').strip()!='PUSH':return
        run('git','commit','-m','Publish PromptDock '+updater82.VERSION,cwd=target)
        run('git','push','origin','HEAD:refs/heads/'+BRANCH,cwd=target)
        print('Исходники отправлены. Проверьте результат GitHub Actions. Релиз может не появиться при ограничениях прав или Actions.')
if __name__=='__main__':main()
