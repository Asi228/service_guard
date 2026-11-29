# ServiceGuard 企业内网服务健康巡检系统

ServiceGuard 是一个基于 Django、Django REST Framework、MySQL、Celery、Redis 和 Celery Beat 的企业内网 HTTP 服务管理与健康巡检系统。

项目实现了服务、环境和负责团队的 CRUD 接口，支持按需执行 HTTP 健康检查；服务调用 Token 使用 Fernet 对称加密后落库；Celery Beat 每 8 小时触发 Token 轮换，并在每天 00:00 按环境、团队和服务维度统计前一自然日（24 小时）的健康率。

## 技术栈

- Python 3.12
- Django 5.2
- Django REST Framework
- MySQL 8
- Redis
- Celery / Celery Beat
- HTTPX
- cryptography（Fernet）
- drf-spectacular（OpenAPI / Swagger）
- pytest / pytest-django

## 业务模型

- `Environment`：服务环境，初始化迁移会创建 `dev`、`test`、`prod`。
- `Team`：服务负责团队。
- `Service`：内网服务、健康检查地址、预期状态码和加密 Token。
- `HealthCheck`：每次健康检查的结果、HTTP 状态码和响应耗时。
- `TokenRotation`：Token 轮换的加密审计记录，不通过公共 API 暴露。
- `HealthStatistic`：按服务保存环境、团队、统计周期和健康率。

健康率计算公式：

```text
健康率 = 成功巡检次数 / 巡检总次数 × 100%
```

统计周期内没有巡检记录时，健康率记为 `0.00%`。

## 快速启动（Docker Compose）

### 1. 创建环境配置

```powershell
Copy-Item .env.example .env
```

修改 `.env` 中的所有示例密码和密钥。生成 Fernet 加密密钥：

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

把输出结果填入 `TOKEN_ENCRYPTION_KEY`。已经加密的数据必须使用原密钥解密，因此生产环境应通过安全的密钥管理系统保存该密钥。

### 2. 启动服务

```powershell
docker compose up --build -d
```

该命令会启动：

- MySQL：`localhost:3306`
- Redis：`localhost:6379`
- Django：`http://localhost:8000`
- Celery Worker
- Celery Beat

### 3. 创建管理员

```powershell
docker compose exec web python manage.py createsuperuser
```

访问地址：

- 可视化运维控制台：<http://localhost:8000/>
- Swagger API 文档：<http://localhost:8000/api/docs/>
- Django Admin：<http://localhost:8000/admin/>
- DRF 登录：<http://localhost:8000/api/auth/login/>

## 可视化运维控制台

项目内置基于 Django Template 的响应式前端，不依赖 Node.js 或外部 CDN。登录后可以直接完成：

- 查看服务数量、今日巡检、健康率和近 7 日趋势
- 创建、编辑、筛选和删除内网服务
- 一键触发指定服务的 HTTP 健康检查
- 管理负责团队和运行环境
- 查询巡检历史及每日健康率统计
- 在桌面端和移动端自适应显示

控制台沿用 Django 用户认证，首次运行后通过下面的命令创建登录账号：

```powershell
python manage.py createsuperuser
```

## 本机启动

先启动 MySQL 和 Redis，并把 `.env` 中的主机改为：

```env
MYSQL_HOST=127.0.0.1
CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1
```

然后执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

另开两个终端启动 Celery。Windows 开发环境使用 `solo` 执行池：

```powershell
celery -A service_guard worker --loglevel=info --pool=solo
celery -A service_guard beat --loglevel=info
```

Linux/macOS 不需要给 Worker 添加 `--pool=solo`。

## API

接口默认要求登录认证，支持 Django Session Authentication 和 Basic Authentication。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/api/environments/` | 查询或创建环境 |
| GET/PUT/PATCH/DELETE | `/api/environments/{id}/` | 环境详情和维护 |
| GET/POST | `/api/teams/` | 查询或创建团队 |
| GET/PUT/PATCH/DELETE | `/api/teams/{id}/` | 团队详情和维护 |
| GET/POST | `/api/services/` | 查询或创建服务 |
| GET/PUT/PATCH/DELETE | `/api/services/{id}/` | 服务详情和维护 |
| POST | `/api/services/{id}/health-check/` | 按需执行健康检查 |
| GET | `/api/health-checks/` | 查询巡检记录 |
| GET | `/api/health-statistics/` | 查询每日健康率统计 |

服务列表支持 `environment`、`team` 和 `is_active` 查询参数；巡检记录支持 `service` 和 `is_success`；统计记录支持 `service`、`environment` 和 `team`。

创建服务示例：

```bash
curl -u admin:password -X POST http://localhost:8000/api/services/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "订单服务",
    "environment": 3,
    "team": 1,
    "base_url": "https://orders.internal.example.com",
    "health_path": "/health",
    "expected_status_codes": [200, 204],
    "timeout_seconds": 5,
    "token": "replace-with-service-token",
    "is_active": true
  }'
```

`token` 是只写字段，API 响应、列表接口和 Swagger 响应模型均不会返回 Token 明文或密文。

## 定时任务

Celery Beat 配置位于 `service_guard/celery.py`：

- `00:00、08:00、16:00`：为所有启用服务随机生成新 Token，加密保存并创建轮换记录。
- 每天 `00:00`：统计前一自然日 `[00:00, 次日00:00)` 的巡检数据并入库。

每日统计使用唯一约束和 `update_or_create`，同一统计周期重复执行不会产生重复记录。

> 当前轮换任务负责生成和保存新 Token。真实企业环境中还应在保存前调用目标服务或密钥管理平台的 Token 更新接口，确保双方 Token 同步；这部分依赖企业内部系统，未在本独立项目中伪造。

## 请求耗时中间件

所有 Django 响应都会添加响应头：

```text
X-Request-Duration-ms: 12.34
```

请求方法、路径、状态码和耗时同时写入控制台日志。

## 测试

测试使用独立的内存 SQLite 数据库，不依赖本机 MySQL 或 Redis，也不会改变生产数据库配置：

```powershell
pytest
```

测试覆盖 Token 加密与隐藏、CRUD 鉴权、按需健康检查、网络异常记录、Token 轮换、每日统计幂等性以及请求耗时响应头。

## 安全说明

- `.env`、虚拟环境、IDE 配置、日志和 Celery 本地状态均被 `.gitignore` 排除。
- Django 密钥、数据库密码和 Token 加密密钥只从环境变量读取。
- 服务 Token 通过 Fernet 加密落库，公共 API 不返回明文或密文。
- 健康检查默认验证 HTTPS 证书，并设置 1 到 60 秒的超时限制。
- 本项目用于企业内网巡检，服务地址应由受信任管理员配置。生产部署还应增加网络出口白名单以降低 SSRF 风险。

## 上传 GitHub / Gitee

确认 `.env` 没有被追踪后初始化仓库：

```powershell
git init
git add .
git status
git commit -m "feat: implement ServiceGuard health inspection system"
```

添加远程仓库并推送前，请再次执行 `git status`，确保 `.env`、`.venv` 和 `.idea` 不在提交列表中。
