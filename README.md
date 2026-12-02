# 舌响 · 木制响板闭摆片击音一致性试替

渔歌民乐教室的志愿老师用木制响板教合拍。换件时，单片声音清楚也可能左右声底不同，甚至复听才遇到连击。过去更换时直接擦掉旧序号，回查很费时。这里登记左右片和卡耳、合成击音包络、两片配套及独立复听，保存前后序号。

| 环节 | 工作 |
|---|---|
| 木片档案 | 管理左右手和卡耳宽度，查原有配套。 |
| 模拟击音 | 输入低频占比和 12 个包络读数，异步判断清晰、抖响或闷。 |
| 配片试替 | 单片合格、左右安装匹配且低频差不超过夹座约定值。 |
| 独立复听 | 检查双击及重测差异，失败保留旧两件，通过才更改现用序号。 |

```sh
cp .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

网关 `http://127.0.0.1:18491`，FastAPI `19491`，PostgreSQL `17991`，`GET /openapi.json` 获取接口。账号 viewer、operator、admin 通过 `POST /auth/login` 获取 JWT，密码分别为 `viewer-hexin-demo`、`operator-hexin-demo`、`admin-hexin-demo`。权限为查询、采声与配片、独立复听与审计。

1. 09:00 查 `WOOD-CLASS-12` 的 `OLD-L`、`OLD-R`。
2. 09:15 输入 `cand-left-12bins.json`，峰值 0.98，低频 0.34，模型判清晰。
3. 09:18 右片第一读数 0.56，比左片差 0.22，停止配套。
4. 09:27 右片另一读数 0.39，与左片匹配，保留旧两件编号并开复听单。
5. 09:40 发现双击，记录结果并继续使用旧组合。
6. 09:53 复听 0.35、0.38，双击解除，签发新组合。

模型提取低频、峰值、归一化峰位、尾段能量分数与尾段摆动量，标准化后用 sklearn RBF SVM，`C=4`。训练依赖三类共至少 30 条，演示为 72 条，固定历史可重算。复听要求对单片试敲值的误差不超过 0.05，也需要两片低频差在夹座门限内。

接口为 `GET /plates`、`GET /clapper-sets/{id}`、`POST /plates/{id}/strikes`、`GET /strikes/{id}`、`POST /clapper-sets/{id}/pairs`、`GET /listening-pairs/{id}` 和 `POST /listening-pairs/{id}/relisten`。

角色在 `core/access.py`、`migrations/001_core.sql` 和路由，音质分类及配片状态在 `migrations/020_strike_stand.sql` 至 `040_independent_listen.sql`、`domain/strike_svm.py`、`domain/pairing.py` 与 `domain/listening.py`。五服务为 Nginx、FastAPI、Python worker、PostgreSQL、Redis。领域实现与迁移在 `backend/domain/`、`backend/migrations/`，配置见 `.env.example`。机外部署换独立口令；重置演示用 `docker compose down -v --remove-orphans`。MIT License。
