# uprprc-parse-mnbvc

基于 Docling 的 PDF 解析实验场，抽离自 finepdfs，使用 PyMuPDF 后端与自定义后处理（段落/列表/页码修正）。项目随仓附带 `docling`/`docling-core`/`docling-ibm-models` 源码，并通过 uv workspace 默认优先使用本地版本。

## 快速开始

1) 安装依赖（推荐 uv，自动链接本地 Docling 源）  
`uv sync`

2) 运行最小解析示例  
`uv run python scripts/run_docling_demo.py <pdf_or_dir> -o outputs/docling_demo`

- 也可传入 `.txt` 列表文件（逐行一个 PDF 路径，可含目录或相对路径），例如：  
  `uv run python scripts/run_docling_demo.py pdf_list.txt -o outputs/list_run`

常用参数：`--limit N` 限制样本数，`--timeout 600` 单文档超时秒数，`--keep-doc-dict` 保留完整 Docling 文档字典（体积大，默认丢弃）。

输出：每个 PDF 生成 `<name>.txt` 与 `<name>.meta.json`。文本已过段落合并、列表修正、页码移除；元数据包含页数、偏移、日志、转换状态与结构化 `json_context`（按 `doc_type.ContentBlock` 定义）。


## 可选：启用 pymupdf_layout

PyMuPDF 在运行时会提示可选的商业扩展 `pymupdf_layout` 用于增强版面分析。若你已获得其许可，可按以下步骤启用：

1. 安装扩展（不会影响默认依赖）：  
   `uv add pymupdf-layout`  
2. 配置许可证，设置环境变量 `PYMUPDF_LAYOUT_LICENSE`（或使用 CLI 参数传入）。  
3. 运行 demo 时附加 `--use-pymupdf-layout`，例如：  
   `uv run python scripts/run_docling_demo.py demo_pdf/ -o outputs/demo --use-pymupdf-layout`

若未安装/未授权，启用开关会自动回退到默认流程，并在日志中提示原因。


3797028

3797028/86400