# CineFlow · 智能电影票务系统接口自动化测试平台

《接口自动化测试》课程结课项目。

- 远程仓库地址：`<待填：Gitee/GitHub 仓库 URL>`
- 被测系统：FastAPI 电影票务系统
- 接口文档：http://211.159.177.213:8000/docs

## 成员与分工

| 学号 | 姓名 | 负责内容 |
|---|---|---|
| <待填> | <待填> | <待填：探针与用例设计 / 框架实现 / 工程化 / CI 与交付> |
| <待填> | <待填> | <待填> |

## 一、安装依赖

```bash
pip install -r requirements.txt
```

## 二、运行测试

```bash
# 全量执行并收集 Allure 结果
pytest -v --alluredir=allure-results
```

> 测试账号为每次运行自动注册的唯一账号（随机密码），无需手工准备账号；
> 测试期间创建的订单会在用例结束时自动取消，不会长期占用共享服务器座位。

## 三、查看报告

```bash
# 本地查看（Allure CLI + JDK）
allure generate allure-results -o allure-report --clean
allure open allure-report

# 或直接打开单文件版（无需任何环境）
# Allure报告.html
```

## 目录结构

```
├── README.md            # 本文件
├── requirements.txt     # 依赖清单
├── pytest.ini           # pytest 配置与标记注册
├── .gitignore           # 忽略日志、报告、密钥
├── Jenkinsfile          # 持续集成流水线
├── config/
│   ├── env.yaml         # 地址、超时、账号前缀、目录约定
│   └── data/            # 参数化数据（YAML）
├── common/              # 公共能力层
│   ├── http_client.py   # 统一请求层（Session/超时/重试/Token注入/脱敏日志）
│   ├── read_config.py   # YAML 配置读取 + 环境变量覆盖
│   ├── log_util.py      # 日志双输出与敏感信息脱敏
│   └── token_manager.py # Token 获取与注入
├── tests/               # 用例层（只写用例和断言）
│   ├── conftest.py      # 公共 fixture：登录态/请求客户端/订单清理
│   ├── test_auth.py     # 注册/登录/鉴权（17 条）
│   ├── test_movies.py   # 电影列表/搜索/筛选/详情（14 条）
│   ├── test_sessions.py # 场次/座位图/影厅（10 条）
│   ├── test_orders.py   # 下单/支付/取消/越权（20 条）
│   ├── test_wallet.py   # 钱包/充值（11 条）
│   └── test_permission.py # 权限边界矩阵（14 条）
├── docs/                # 设计文档
│   ├── 01-接口清单.md
│   ├── 02-探针记录.md
│   ├── 03-测试用例设计.md
│   └── 04-实训报告.md
├── logs/                # 运行日志（不进仓库）
└── allure-results/      # Allure 原始结果（不进仓库）
```

## 换环境指南（改配置不改代码）

- 换被测环境：`config/env.yaml` 的 `base_url` 或环境变量 `CINEFLOW_BASE_URL`；
- 其他一律不动代码。

## 共享服务器使用纪律

1. 账号唯一化（时间戳后缀），不修改他人数据；
2. 下单后必须取消订单，测试框架自动兜底清理；
3. 不调用管理端写接口，不做并发和压力测试；
4. 不把电影、影厅、场次等数据写死在断言里。
