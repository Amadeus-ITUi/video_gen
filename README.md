# LoongCar Video Collector

一个用于分类视频数据采集的本地网页控制台，采用 `FastAPI + OpenCV + YAML` 的分层架构。

## 结构

- `scripts.py`: 启动入口，运行后会启动本地 Web 服务
- `app/config.py`: 配置加载、更新与持久化
- `app/capture.py`: 摄像头扫描、打开、读帧、参数回退
- `app/recording.py`: 录制状态机与视频写入
- `app/storage.py`: 目录准备、文件命名、序号管理
- `app/controller.py`: 运行态控制、状态聚合、预览帧维护
- `app/web.py`: HTML 页面与 API 接口
- `config.yaml`: 摄像头、录制、UI 与类别配置

## 安装

```bash
pip install -r requirements.txt
```

## 启动

```bash
python scripts.py
```

启动后会自动打开浏览器；如果没有自动打开，可手动访问 `http://127.0.0.1:8000`。

## 页面能力

- 浏览器中查看实时预览
- 启动前直接修改当前摄像头的后端、FourCC、分辨率、FPS、编码器优先级
- 启动后锁定摄像头参数，停止后重新允许编辑
- 开始和停止录制，实时查看状态与输出文件

## 配置

你可以在 `config.yaml` 中预设：

- 摄像头默认索引与扫描范围
- 当前摄像头要使用的后端、FourCC、分辨率、FPS
- 录制编码器优先级
- 数据类别列表
- 输出目录和界面参数
