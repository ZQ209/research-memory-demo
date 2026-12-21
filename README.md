# 实验记忆库 Demo

科研实验记录、证据与论文关联的本地演示原型。

## 本地运行

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

打开 `http://127.0.0.1:5000`。

## 公开演示模式

```powershell
$env:PUBLIC_DEMO="1"
.\.venv\Scripts\python.exe app.py
```

公开演示模式只允许浏览和搜索，不允许修改实验记录。

## 部署说明

仓库包含 `render.yaml`，可在 Render 中通过 Blueprint 部署。免费方案使用临时磁盘，
重新部署或实例重启后会恢复为三条示例记录；这适合早期公开演示，不适合保存真实用户数据。

## 数据与隐私

- 演示站只包含用于展示的示例实验；
- 本地编辑模式的数据保存在 `experiments.db`；
- 当前没有账号、团队权限与端到端加密，不应让真实用户上传未发表数据。
