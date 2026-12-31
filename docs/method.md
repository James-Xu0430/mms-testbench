# 接口与测量方法

将组员的自包含 SPICE 子电路放入 `dut/`。每个文件需包含该模块的所有依赖，使用全局 vdd!、gnd!，不含 `.global`、`.lib`、`.tran`、`.end`。本工具不会修改原件。顶层文件仅留一个版本。Python 3.7+，仅用标准库。

| 文件 | 子电路 | 引脚顺序，所有总线均从 7 到 0 |
|---|---|---|
| MMS_CMP.sp | MMS_CMP | data、max_q、min_q、gt_max、lt_min |
| MMS_REG_CTRL.sp | MMS_REG_CTRL | clk、reset、start、valid、data、gt_max、lt_min、max_q、min_q |
| MMSxx.sp | MMS_26F | clk、reset、start、vaild、data、max、min |

xx 换成两位组号。顶层第四脚按位置连接，拼成 valid 可测但汇总会警告，提交前按老师模板核实。默认 reset 高有效，低有效时在每次命令后加 `--reset low`。下列命令可分别执行。缺某模块时直接测已有模块。

```bash
cd ~/MMS_Test
bash run.sh smoke cmp
bash run.sh smoke reg
bash run.sh smoke top
bash run.sh smoke all
bash run.sh speed all
bash run.sh speed top --periods 1200,1150,1100,1050,1000 --full
bash run.sh pvt top --periods 5000 --full
bash run.sh pvt top --periods 5000 --step 1 --full
```

`smoke` 默认 5000 ps。`speed` 在 TT、25 ℃、额定电压从长到短扫 10 个周期。先粗扫，再在最快通过和相邻失败周期间缩小步长。最短通过点受所选周期及向量限制，所有点通过时继续向短周期探测。比较模块的 T 表示向量间隔。`pvt` 对每个给定周期固定 T 扫 TT、FF、SF(snfp)、FS(fnsp)、SS(ss)，默认 90%、100%、110% 共 15 点，步长 1% 时共 105 点。离散通过不能证明连续区间；边界附近应进一步验证。全角工作周期和 TT 最短周期分别报告。所有命令可加 `--vnom 1.0`，额定上限 1.1 V。`--lib` 可改模型路径。

## 判定和计量

- 默认 15 组比较向量覆盖相等、全负、跨零、边界和仅反馈变化。先做 4 次单输入翻转，提取驱动后输入到标志的 50% 交越延迟，汇总取最大值，原值见 ti0…ti3 和 to0…to3。只代表所测路径。时序模块默认 15 拍，含首项为负或零、无效保持、start 与 valid 同高、拍间异步复位和末项更新。`--full` 追加长度 1–32 的连续多段。寄存模块的比较标志由沿前参考状态计算。初测与扩展测量窗口不同，跨版本比较固定同一组选项。
- 默认两级驱动取教程模型下限 L=36 nm、Wn=108 nm，Wp=216 nm 暂按教程示例比例，次级宽度 4 倍。对称性和课程最小尺寸尚需用实际 PDK 与助教口径核实，可用 `--wn 108 --wp 216 --length 36` 调整，单位 nm。原始边沿 10 ps，每个输出 20 fF。子模块也用这一负载作统一独测，功耗不能直接相加推算整机。
- 原始输入在前一上升沿发出。时序网表先测驱动后 clk 的 50% 上升沿，再重跑检查下一采样沿之前 0.1T 整窗。每位预期高取 MIN ≥0.7VDD、预期低取 MAX ≤0.3VDD，阈值是保守工程选择。两次时钟差超 1 ps 报错。第 5 拍（从 0 编号）在无效保持期间插入拍间复位，释放前另查清零，下一拍接收 9。该拍输入表的参考值是复位前状态，`expected.csv` 记录实际检查窗口。比较器按每个向量末 10% 检查。
- 驱动器独立 VDRV 供电。P = −VDD × AVG I(VVDD)，E = P × 窗口时长 / N，N 为输入记录数。时序窗口从首条记录采样沿起到最后一条记录的下一沿，含 start、保持和拍间复位，不含上电初始化。比较器从首向量发出起计 N 个间隔。`P_uW` 是微瓦，`E_fJ` 是每周期飞焦，`ET_fJ_ps` 是飞焦·皮秒。课程 FOM 取整机 TT 额定电压下最短通过实测周期对应的 E×T。FAIL 行只用于诊断。
- 面积只提供层次展开的 MOS 数和 Σ(W×L×M)，单位 µm²，不等于版图面积。支持固定数值 W、L 和 M 的常规 M 管与 X 子电路。复杂参数、多指、缺定义等可能标 NA，模型缩放和版图寄生需另核。没有用驱动器计入面积。

## 查结果

每次运行生成独立的 `runs/时间戳/`，`args.txt`、脚本快照、输入表及 DUT 哈希用于复现。`summary.csv` 汇总全部工况，`shortest_pass.csv` 只在有通过周期时生成。PVT 模式要求所扫点在同一周期全部通过，表内功耗取该周期 TT 额定点。`first` 指向首错周期/引脚。每个工况保留 dut.sp、test.sp、test.lis（追加 mt0）、test.mt0、波形和逐位 actual.csv。`ERROR` 或 `MISSING` 先检查 note、模型路径、ALPS 日志、测量文件格式和时钟，不能视为通过。用 iWave 打开 test.tr0 留存典型和极端边界截图。`preview.sp` 只供检查，时钟沿为名义估计，不能代替正式运行。

## 报告声明建议

按实际使用情况填写。AI 辅助编写 EDA 工具调用、激励格式转换、测量结果采集和核对脚本。报告中的电路结构、设计思想由小组完成，实测数字须来自小组网表的 ALPS 原始输出并经人工核验。不要把离线自检记为电路测试成绩。
