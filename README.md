# STM32F103 四通道逻辑分析仪

用 TIM1 更新事件触发 DMA 读取 GPIO，保留触发前后的数字波形。主机工具支持 CSV 导出、UART / SPI / I²C 基础解码和 Qt 波形浏览。

**验证状态**　主机端 C 触发测试、Python 解码测试及离屏 Qt 预览已运行。固件尚未做开发板采样验证，下面的速率为定时器配置值。示例图来自合成数据。

![四通道合成波形与 UART 解码](examples/preview.png)

## 无开发板演示

在本目录使用 Python 3.9+，无需安装依赖即可运行命令行示例。

```bash
python3 host/analyzer.py --demo --decode uart --save demo.la --csv demo.csv
```

CH0 上依次解出 `0x48` 和 `0x69`，即 Hi。另三路为不同周期的方波。安装依赖后打开查看器，启动时自动载入同一示例。使用倍率和底部滑条检查边沿，Open .la 可加载其他文件。

```bash
python3 -m pip install -r requirements.txt
python3 host/viewer.py
```

Windows CMD 下可将 python3 换为 py。查看器按当前窗口显示前三条解码事件，完整结果用命令行读取。UART 界面使用 9600，命令行可用 `--baud` 修改。

## 固件与采样

目标为 STM32F103C8T6 裸机，按复位后的 HSI 8 MHz 计算，Flash 起始地址 0x08000000。需要 GNU Arm Embedded 工具链。先检查目标板原理图，确认输入没有被板上其他输出驱动。仅用于共地的 3.3 V 数字信号。

```bash
make test
make firmware
```

第一条使用本机 C 编译器和 Python 测试逻辑。第二条生成 `build/analyzer.elf` 和 `build/analyzer.bin`，不会自动烧录。使用单独的 MCU 或确认原固件可恢复后再通过 SWD 下载。

| 信号 | 引脚或设置 |
| --- | --- |
| CH0 / CH1 / CH2 / CH3 | PA4 / PA5 / PA6 / PA7，输入悬空，未用通道需给定稳定电平 |
| 串口 | PA9 TX 接 USB-TTL RX，PA10 RX 接 TX，共地，38400 8N1 |
| 采样 | TIM1_UP → DMA1 通道 5 → GPIOA_IDR 半字读取，主循环提取位 4–7 |

每次发送一个 ASCII 数字，采集一帧后停止。将 COM5 换成自己的端口。

```bash
python3 host/analyzer.py --device COM5 --cmd 6 --save edge.la
python3 host/analyzer.py --file edge.la --decode uart --csv edge.csv
```

| 模式 | 25 kSa/s | 50 kSa/s | 100 kSa/s |
| --- | --- | --- | --- |
| 立即 | 1 | 2 | 3 |
| CH0 上升沿 | 4 | 5 | 6 |
| CH0 下降沿 | 7 | 8 | 9 |

[触发逻辑](firmware/trigger.h) 先收满 512 个历史点，再等待指定边沿。边沿对应下标 512，之后保留 1,535 点。立即模式从第一个点开始。DMA 使用两个 256 点半区。约 3 秒未触发返回 `ERR timeout`，传输错误或发现处理落后则返回 `ERR dma`，此时应降低速率。HSI 频差与每半区的处理耗时都需实板检查。

[帧格式](host/analyzer.py) 为 ASCII 头 `LA1 <命令数字>\n`、2,048 个单字节采样和大端 CRC16。校验只覆盖采样，初值 0xFFFF，多项式 0x1021。每字节低四位依次为 CH0–3。发送期间不采样。

## 解码范围与验证

- UART 使用 CH0，8N1、低位在先。采样率至少为波特率的 4 倍，建议留出更多余量。
- SPI 使用 CH0 时钟、CH1 MOSI、CH2 低有效片选，模式 0、高位在先。记录需包括片选下降沿。
- I²C 使用 CH0 SCL、CH1 SDA，支持起止条件、7 位地址和 ACK。只适合低速测试波形，100 kSa/s 不能可靠解码 100 kHz 总线。
- 首次实板检查可从 25 kSa/s 立即模式开始，输入已知 1 kHz 方波，核对相邻上升沿是否约隔 25 点。再试上升沿触发，确认 CSV 的零时刻对应跳变。

[寄存器实现](firmware/main.c) · [设备参考手册 RM0008](https://www.st.com/resource/en/reference_manual/rm0008-stm32f103xx-advanced-armbased-32bit-mcus-stmicroelectronics.pdf) · [器件数据手册](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf)

项目为 AI 生成的公开学习示例，未使用厂商固件库。
