# MMS Testbench

面向 `MMS_26F` 流式有符号极值电路的 ALPS 测试平台。比较模块、寄存控制模块、整机均可独立测试。支持逐位判错、周期扫描、PVT 扫描和 PPA 汇总。

**验证状态**　已通过本地 Python 自检和 Linux 预览。课程服务器上的 ALPS 联调及组员网表实测待完成。仓库只提供测试代码、参考用例及安装工具，不含设计网表、工艺库或实测成绩。

## 先看用例

| 文件 | 规模 | 关注点 |
|---|---:|---|
| [比较模块](cases/cmp_smoke.csv) | 15 组 | 符号位、相等、边界、反馈单独变化、两路标志翻转 |
| [寄存控制与整机初测](cases/stream_smoke.csv) | 15 拍 | 负数首项、无效保持、异步复位、start 优先、首项为零、最终值 |
| [寄存控制与整机扩展](cases/stream_full.csv) | 607 拍 | 含初测，追加长度 1 至 32 的连续序列，末项改变极值 |

[用例字段与逐拍示例](cases/README.md) · [引脚顺序、测量窗口与结果解释](docs/method.md)

## 在课程服务器运行

**已有仓库目录**　在仓库根目录打开 Linux 终端，执行 `bash menu.sh`。要求 Python 3.7+，仅用标准库。启动脚本会尝试加载课程 EDA 环境。

**仅能使用远程桌面剪贴板**　在本机下载并打开 [安装页面](vnc/MMS_VNC.html)，或完整复制 [纯文本安装命令](vnc/MMS_VNC.txt)。发送到远程剪贴板，在 Linux 终端粘贴并回车。脚本在 `~/MMS_Desk` 建立独立副本，遇到不同版本会停止，已有文件不会被覆盖。下次运行 `bash ~/MMS_Desk/menu.sh`。两种方式的网表和结果各自存放在相应目录中。

1. 输入 `1` 检查环境并运行课程教程反相器。`ALPS OK` 只说明该示例和结果解析成功。
2. 输入 `2` 粘贴一份完整网表，最后单独输入 `MMS_END`。也可以直接把文件放进 `dut/`。
3. 输入 `8` 核实复位极性、额定电压和周期，默认高有效、1.0 V、5000 ps。参数仅当前菜单会话有效。
4. 输入 `3` 初测已有模块。用 `4` 扫周期、`5` 测 15 个 PVT 点、`6` 跑扩展用例、`7` 查看最近一份汇总。`9` 可离线预览，`0` 退出。

| 目标 | 需要的文件 | 单独初测 |
|---|---|---|
| 比较 | `dut/MMS_CMP.sp` | `bash run.sh smoke cmp` |
| 寄存控制 | `dut/MMS_REG_CTRL.sp` | `bash run.sh smoke reg` |
| 整机 | `dut/MMSxx.sp`，xx 为两位组号 | `bash run.sh smoke top` |

三份网表齐全后可执行 `bash run.sh smoke all`。命令行示例以完整仓库为准。脚本将每次运行独立保存在 `runs/时间戳/`，先看 `summary.csv`，再按 `first` 定位 `actual.csv` 内的周期和引脚。`PREVIEW` 仅表示生成了测试文件。`FAIL` 表示判定不通过，`ERROR` 表示流程或测量不完整，遇到 ERROR 会停止当前模块的后续扫描。不要用未完成的扫描下最终结论。

## 离线检查和维护

```bash
python3 -B selftest.py
python3 -B tools/export_cases.py --check
python3 -B tools/check_vnc.py
python3 -B mms.py preview all
```

修改 `mms.py` 中的 `cases()` 后执行 `python3 -B tools/export_cases.py` 更新 CSV。修改菜单、测试脚本或自检后执行 `python3 -B tools/build_vnc.py` 更新安装包。提交对应的源文件和生成文件。GitHub Actions 仅进行离线检查，不需要学校账号和仿真许可证。

## 组内协作

建议使用私有仓库。请勿提交账号表、PDK、课程原件、个人日志或未经授权的网表。`.gitignore` 会排除常见本地文件。正式报告请按课程要求声明 AI 辅助编写工具调用、测试数据处理和结果采集脚本的实际范围。复位极性、顶层 `vaild` 拼写及最小对称驱动尺寸需在定稿前确认。面积列是器件级估算，正式 FOM 应来自整机 TT 额定电压下的实测结果。
