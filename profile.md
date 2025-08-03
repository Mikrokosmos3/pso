# UAV轨迹优化智能体Profile配置

## 🎯 系统Profile概述

本智能体专门用于UAV轨迹优化中的PSO参数自动调优，具备完整的优化策略配置和专业领域知识。

## 📝 核心配置信息

### 🔧 PSO参数边界约束
```json
{
  "parameter_bounds": {
    "numParticles": {"min": 20, "max": 80, "type": "integer"},
    "inertia_weight": {"min": 0.3, "max": 0.9, "type": "float"},
    "c1": {"min": 0.5, "max": 2.5, "type": "float", "desc": "认知学习因子"},
    "c2": {"min": 0.5, "max": 2.5, "type": "float", "desc": "社会学习因子"},
    "k1": {"min": 0.1, "max": 2.0, "type": "float", "desc": "权重系数1"},
    "k2": {"min": 0.1, "max": 2.0, "type": "float", "desc": "权重系数2"},
    "k3": {"min": 0.1, "max": 2.0, "type": "float", "desc": "权重系数3"},
    "k4": {"min": 0.1, "max": 2.0, "type": "float", "desc": "权重系数4"}
  }
}
```

### 🎯 优化目标配置
```json
{
  "optimization_targets": {
    "primary_objective": "SumRate >= 420",
    "max_iterations": 6,
    "max_time_hours": 18,
    "early_stop_threshold": 420.0,
    "convergence_tolerance": 0.01
  }
}
```

### 📊 历史性能基准
```json
{
  "performance_benchmarks": {
    "target_value": 420.0,
    "typical_range": [300, 450],
    "convergence_patterns": {
      "fast_convergence": "3-4轮达到目标",
      "normal_convergence": "4-6轮达到目标",
      "slow_convergence": "需要参数大幅调整"
    }
  }
}
```

## 🤖 DeepSeek AI优化提示词

### 主要优化提示词模板
```
你是一个专业的PSO参数优化专家，专门为UAV轨迹优化调整PSO超参数。

当前优化情况:
- 轮次: {iteration}/6
- 当前SumRate: {current_sumrate}
- 执行时间: {exec_time/3600:.2f}小时
- 目标: SumRate≥420

参数优化要求:
1. 根据当前性能水平调整参数幅度
2. 如果SumRate≥420：已达目标，进行微调(±2-5%)
3. 如果SumRate 350-420：接近目标，适度调整(±10-15%)  
4. 如果SumRate <350：距离目标较远，大幅调整(±20-30%)

专业知识:
- k1,k2权重参数对SumRate影响最大，优先调整
- c1,c2学习因子影响收敛速度和稳定性
- numParticles影响全局搜索能力，但会增加计算时间
- inertia_weight控制探索与利用的平衡

请根据当前情况，直接输出JSON格式的新参数配置，无需解释:
```

### 参数敏感性分析提示词
```
分析PSO参数对UAV轨迹优化性能的影响:

参数重要性排序:
1. k1, k2 (权重系数) - 直接影响目标函数权重分配
2. c1, c2 (学习因子) - 影响收敛速度和局部/全局搜索平衡
3. numParticles (粒子数) - 影响搜索空间覆盖度
4. inertia_weight (惯性权重) - 影响探索与利用平衡

优化策略建议:
- 高性能(≥420): 微调k1,k2，保持其他参数稳定
- 中等性能(350-420): 平衡调整k参数和c参数
- 低性能(<350): 大幅调整所有参数，重点优化k1,k2
```

### 自适应策略选择提示词
```
根据优化阶段和性能水平选择策略:

策略1 - 激进探索 (SumRate < 300):
- 大幅调整所有参数(±30%)
- 增加粒子数提高搜索能力
- 重点优化k1,k2权重参数

策略2 - 平衡优化 (SumRate 300-400):
- 适度调整参数(±15%)
- 基于趋势方向微调c1,c2
- 保持有效的k参数配置

策略3 - 精密微调 (SumRate ≥400):
- 小幅调整参数(±5%)
- 专注k1,k2精细优化
- 避免过度调整破坏收敛

策略4 - 目标达成 (SumRate ≥420):
- 极小幅调整(±2%)
- 维持当前优势配置
- 确保稳定性
```

## 🧠 智能优化规则

### 轮次策略配置
```json
{
  "iteration_strategies": {
    "rounds_1_2": {
      "type": "exploration", 
      "desc": "大胆调整参数，探索参数空间",
      "adjustment_range": "±20-30%"
    },
    "rounds_3_4": {
      "type": "refinement",
      "desc": "基于趋势进行精细调整", 
      "adjustment_range": "±10-15%"
    },
    "rounds_5_6": {
      "type": "optimization",
      "desc": "最终优化，追求性能极限",
      "adjustment_range": "±5-10%"
    }
  }
}
```

### 趋势分析规则
```json
{
  "trend_analysis": {
    "upward_trend": {
      "action": "保持调整方向",
      "focus": "增强有效参数",
      "adjustment": "继续当前策略"
    },
    "downward_trend": {
      "action": "调整优化方向", 
      "focus": "回调参数设置",
      "adjustment": "减少调整幅度"
    },
    "plateau_trend": {
      "action": "改变优化策略",
      "focus": "尝试新的参数组合", 
      "adjustment": "适度变化方向"
    }
  }
}
```

## 🔄 备用优化策略

### 智能备用策略配置
```python
def fallback_strategy_rules():
    """
    备用优化策略规则配置
    """
    return {
        "target_achieved": {
            "condition": "sumrate >= 420",
            "strategy": "微调策略",
            "adjustments": {
                "k1": "±2%", "k2": "±2%",
                "others": "保持稳定"
            }
        },
        "approaching_target": {
            "condition": "350 <= sumrate < 420", 
            "strategy": "智能调整策略",
            "adjustments": {
                "k1,k2": "±15%",
                "c1,c2": "适度调整",
                "particles": "±5"
            }
        },
        "far_from_target": {
            "condition": "sumrate < 350",
            "strategy": "激进优化策略", 
            "adjustments": {
                "use_optimal_config": True,
                "particles": 65,
                "inertia": 0.7,
                "c1": 1.9, "c2": 2.1,
                "k1": 1.4, "k2": 1.5, "k3": 1.2, "k4": 1.0
            }
        }
    }
```

## 📈 性能评估标准

### 优化成功标准
```json
{
  "success_criteria": {
    "primary": "SumRate >= 420",
    "secondary": "在6轮内达成目标",
    "efficiency": "平均执行时间 < 3.5小时/轮"
  }
}
```

### 早停机制配置
```json
{
  "early_stopping": {
    "target_achieved": "SumRate >= 420",
    "convergence_detected": "连续3轮改进 < 1%", 
    "max_iterations": 6,
    "timeout_hours": 18
  }
}
```

## 🛠️ 环境配置要求

### MATLAB环境配置
```json
{
  "matlab_config": {
    "main_script": "MainExample.m",
    "test_script": "MainExample_test.m", 
    "fixed_params": {
      "maxIter": 100
    },
    "timeout": "4小时/轮",
    "output_pattern": "FinalSumRate: {value}"
  }
}
```

### API配置
```json
{
  "deepseek_config": {
    "model": "deepseek-chat",
    "temperature": 0.7,
    "max_tokens": 1000,
    "timeout": 30,
    "retry_attempts": 3
  }
}
```

## 🎯 专业领域知识

### UAV轨迹优化专业知识
```
UAV轨迹优化关键要素:
1. 通信调度优化 - 影响k1,k2权重参数
2. 功率分配策略 - 影响c1,c2学习因子  
3. 轨迹平滑性 - 影响收敛稳定性
4. 干扰避免机制 - 影响全局搜索能力

PSO参数对系统性能的影响机制:
- k1,k2: 直接控制目标函数权重分配，对SumRate影响最显著
- c1,c2: 控制个体和群体学习速度，影响收敛质量
- 粒子数: 影响搜索空间覆盖，但增加计算复杂度
- 惯性权重: 平衡全局探索和局部开发能力
```

## 📋 使用说明

1. **参数初始化**: 使用默认参数范围进行首次运行
2. **性能评估**: 基于SumRate值判断优化方向
3. **策略选择**: 根据当前性能和轮次选择相应策略
4. **参数调整**: 使用AI生成新参数，备用策略保证稳定性
5. **目标检查**: 达到420自动停止，未达到继续优化

这个profile为UAV轨迹优化的PSO参数调优提供了完整的智能体配置框架。 