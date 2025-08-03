# UAV轨迹优化智能参数调优系统

基于DeepSeek AI的PSO参数自动优化系统，支持6轮智能优化，目标SumRate≥420。

## 🚀 快速开始

### 环境安装
```bash
# 创建虚拟环境
conda create -n pso_env python=3.11.11
conda activate pso_env

# 安装依赖
pip install -r requirements.txt
```

**环境要求：** Python 3.8+, MATLAB R2020a+

### 运行系统

#### MCP架构模式（推荐）
```bash
# 启动完整MCP系统（所有服务器 + 客户端）
python run_mcp_system.py
```

#### 传统模式（兼容）
```bash
python main.py
```

选择运行模式：
- `1` - 智能优化模式（6轮AI优化，目标420）
- `2` - 单次测试模式（完整版本）
- `3` - 快速测试模式（测试版本）

#### 手动启动MCP组件
```bash
# 1. 启动文件系统MCP服务器
python file_system.py &

# 2. 启动CVX求解器MCP服务器  
python cvx_power_solver.py &

# 3. 启动DeepSeek优化器MCP服务器
python deepseek_server.py &

# 4. 运行MCP客户端
python mcp_client.py
```

## 🎯 核心功能

### 📝 智能体Profile配置
系统预置了完整的优化配置文件(profile)，包含：PSO参数边界约束、历史性能基准数据、MATLAB运行环境配置、多轮优化策略模板和DeepSeek AI调优规则，为智能参数优化提供完整的上下文信息。详细配置请参见 `profile.md` 文件。

- **智能AI优化**：DeepSeek AI自动分析并优化PSO参数
- **实时MATLAB输出**：完整显示MATLAB运行过程
- **6轮智能限制**：最多6轮优化，达到SumRate≥420自动停止
- **参数自动管理**：自动保存和加载PSO参数配置

## ⚙️ 参数配置

### PSO参数范围
在`sca/input_params/params.json`中配置：

```json
{
  "PSO": {
    "numParticles": 50,     // 粒子数 (20-80)
    "inertia_weight": 0.7,  // 惯性权重 (0.3-0.9)
    "c1": 1.5,              // 认知学习因子 (0.5-2.5)
    "c2": 1.5,              // 社会学习因子 (0.5-2.5)
    "k1": 0.1,              // 权重系数1 (0.1-2.0)
    "k2": 0.1,              // 权重系数2 (0.1-2.0)
    "k3": 0.1,              // 权重系数3 (0.1-2.0)
    "k4": 0.1               // 权重系数4 (0.1-2.0)
  }
}
```

**⚠️ 重要：** `maxIter`已在MATLAB代码中固定为100。

### 🎯 优化目标

**核心目标：**
- **SumRate≥420**：达到目标后自动停止优化
- **6轮限制**：最多进行6轮优化，确保时间可控

**分轮优化策略：**
- **第1-2轮**：探索参数空间，建立基线性能
- **第3-4轮**：基于趋势进行精细调整
- **第5-6轮**：最终优化，追求性能极限

## 🏗️ 系统架构

### MCP架构（v3.0）
```
run_mcp_system.py (启动管理器)
├── file_system.py (文件系统MCP服务器)
├── cvx_power_solver.py (CVX求解器MCP服务器)
├── deepseek_server.py (DeepSeek优化器MCP服务器)
└── mcp_client.py (MCP客户端协调器)
    ├── 读取/写入params.json
    ├── 调用CVX求解器服务
    ├── 实时显示MATLAB输出
    ├── 调用DeepSeek优化服务
    └── 目标检查(≥420)
```

### 传统架构（兼容）
```
main.py (Python主程序)
├── AutoOptimizer类
│   ├── 读取/写入params.json
│   ├── 运行MATLAB代码
│   ├── 实时显示MATLAB输出
│   ├── DeepSeek参数优化
│   └── 目标检查(≥420)
├── 智能优化模式（6轮限制）
├── 单次测试模式
└── 快速测试模式
```

### MATLAB核心
```
sca/MainExample.m (MATLAB主程序)
├── 读取params.json参数
├── 运行PSO优化算法
└── 输出FinalSumRate值
```

## 📊 优化流程

1. **读取参数** → `sca/input_params/params.json`
2. **运行MATLAB** → `sca/MainExample.m`（约3小时）
3. **实时显示** → MATLAB运行状态和进度
4. **提取性能** → SumRate值
5. **目标检查** → 是否达到420，达到则停止
6. **AI优化** → DeepSeek生成新参数
7. **更新配置** → 写入新参数
8. **重复迭代** → 最多6轮

## 📁 输出结果

- `LLM.log` - 详细运行日志
- `sca/output_results/optimization_report.json` - 优化报告
- `sca/output_results/trajectory.png` - 轨迹可视化
- `sca/output_results/results.mat` - MATLAB结果

## 🛠️ 故障排除

**常见问题：**
1. **MATLAB运行失败** - 检查MATLAB安装和PATH
2. **参数文件错误** - 确保JSON格式正确
3. **API调用失败** - 检查DeepSeek API密钥和网络
4. **运行超时** - 每轮设定4小时超时

## 🔧 重要修改

### MATLAB代码修改
- **固定maxIter=100** - 不再从JSON读取
- **保持其他参数从JSON读取** - 确保优化功能正常

### 智能优化升级
- **6轮限制** - 硬性限制，最多18小时
- **目标自动停止** - SumRate≥420时自动停止
- **实时输出** - 完整显示MATLAB运行状态
- **自动AI优化** - 每轮自动调用，无需人工干预

## ⚠️ 注意事项

1. **执行时间** - 每次MATLAB运行约3小时
2. **API成本** - DeepSeek API调用产生费用
3. **硬性限制** - 系统绝对不会超过6轮优化
4. **目标导向** - 达到420即自动停止，不追求更高分数