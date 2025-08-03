#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于MCP架构的UAV轨迹优化智能参数调优系统
使用您配置的cvx_power_solver和file_system MCP服务器
"""
import asyncio
import json
import re
import time
import os
import sys
import requests
from datetime import datetime

# MCP客户端导入
try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    HAS_MCP = True
except ImportError:
    print("警告: MCP模块未找到，将使用兼容模式")
    HAS_MCP = False

class MCPAutoOptimizer:
    def __init__(self, deepseek_api_key="sk-44d96c78f0864041a656d10a7400cfdf"):
        self.deepseek_api_key = deepseek_api_key
        self.max_iterations = 6  # 最多6轮
        self.target_sumrate = 420.0  # 目标值
        self.params_file = "sca/input_params/params.json"
        self.log_file = "LLM.log"
        self.best_sumrate = 0
        self.best_params = None
        self.history = []
        
        # MCP客户端会话
        self.file_system_session = None
        self.cvx_solver_session = None
        
    def log_print(self, message):
        """打印并记录日志"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] {message}"
        print(log_message)
        sys.stdout.flush()
        
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(log_message + "\n")
        except Exception as e:
            print(f"写入日志失败: {e}")
    
    async def connect_mcp_servers(self):
        """连接到您配置的MCP服务器"""
        if not HAS_MCP:
            self.log_print("❌ MCP模块未安装，无法连接MCP服务器")
            return False
            
        try:
            self.log_print("🔗 连接到file_system MCP服务器...")
            
            # 连接文件系统服务器
            server_params = StdioServerParameters(
                command="python",
                args=["file_system.py"]
            )
            
            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    self.file_system_session = session
                    self.log_print("✅ file_system MCP服务器连接成功")
            
            self.log_print("🔗 连接到cvx_power_solver MCP服务器...")
            
            # 连接CVX求解器服务器
            server_params = StdioServerParameters(
                command="python", 
                args=["cvx_power_solver.py"]
            )
            
            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    self.cvx_solver_session = session
                    self.log_print("✅ cvx_power_solver MCP服务器连接成功")
            
            return True
            
        except Exception as e:
            self.log_print(f"❌ MCP服务器连接失败: {e}")
            return False
    
    async def call_file_system_reader(self, file_path):
        """调用file_system的file_system_reader工具"""
        try:
            if not self.file_system_session:
                self.log_print("❌ file_system服务器未连接")
                return None
            
            result = await self.file_system_session.call_tool(
                "file_system_reader",
                {"file_name": file_path}
            )
            
            self.log_print(f"📁 文件系统读取: {file_path}")
            return result.content[0].text if result.content else None
            
        except Exception as e:
            self.log_print(f"❌ 文件系统调用失败: {e}")
            return None
    
    async def call_cvx_pso_solver(self, params):
        """调用cvx_power_solver的pso_solver工具"""
        try:
            if not self.cvx_solver_session:
                self.log_print("❌ CVX求解器服务器未连接")
                return None
            
            # 构建PSO配置
            pso_config = {
                "n_particles": params["PSO"]["numParticles"],
                "max_iter": params["PSO"]["maxIter"],
                "inertia": params["PSO"]["inertia_weight"],
                "c1": params["PSO"]["c1"],
                "c2": params["PSO"]["c2"],
                "k1": params["PSO"]["k1"],
                "k2": params["PSO"]["k2"],
                "k3": params["PSO"]["k3"],
                "k4": params["PSO"]["k4"]
            }
            
            self.log_print("🔧 调用CVX求解器进行优化...")
            
            result = await self.cvx_solver_session.call_tool(
                "pso_solver",
                pso_config
            )
            
            return result.content[0].text if result.content else None
            
        except Exception as e:
            self.log_print(f"❌ CVX求解器调用失败: {e}")
            return None
    
    def load_params(self):
        """加载当前参数配置"""
        try:
            with open(self.params_file, "r", encoding="utf-8") as f:
                params = json.load(f)
            self.log_print(f"📋 成功加载参数: {json.dumps(params, ensure_ascii=False)}")
            return params
        except Exception as e:
            self.log_print(f"❌ 加载参数失败: {e}")
            return None
    
    def save_params(self, params):
        """保存参数配置"""
        try:
            with open(self.params_file, "w", encoding="utf-8") as f:
                json.dump(params, f, indent=2, ensure_ascii=False)
            self.log_print(f"💾 参数已保存: {json.dumps(params, ensure_ascii=False)}")
            return True
        except Exception as e:
            self.log_print(f"❌ 保存参数失败: {e}")
            return False
    
    def extract_sumrate_from_output(self, output):
        """从MATLAB输出中提取sumrate值"""
        # 查找FinalSumRate输出
        pattern = r'FinalSumRate:\s*([\d.]+)'
        match = re.search(pattern, output)
        if match:
            sumrate = float(match.group(1))
            self.log_print(f"✅ 成功提取FinalSumRate: {sumrate:.4f}")
            return sumrate
        
        # 尝试其他可能的sumrate输出模式
        patterns = [
            r'gBestScore_sumrate\s*=\s*([\d.]+)',
            r'sumrate\s*=\s*([\d.]+)',
            r'final_sumrate\s*=\s*([\d.]+)',
            r'Best Score = ([\d.]+), sumrate = ([\d.]+)',
            r'Iteration \d+: Best Score = [\d.]+, sumrate = ([\d.]+)',
            r'Q_sumrate\s*=\s*([\d.]+)',
            r'P_sumrate\s*=\s*([\d.]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, output)
            if match:
                groups = match.groups()
                sumrate = float(groups[-1])
                self.log_print(f"✅ 从模式 '{pattern}' 提取SumRate: {sumrate:.4f}")
                return sumrate
        
        self.log_print("⚠️ 未能从MATLAB输出中提取sumrate值")
        return 0.0
    
    async def optimize_params_with_deepseek(self, current_params, current_sumrate, exec_time, iteration):
        """使用DeepSeek API优化参数"""
        try:
            self.log_print("🚀 正在调用DeepSeek API进行智能参数优化...")
            
            # 构建优化提示词
            prompt = self._build_optimization_prompt(current_params, current_sumrate, exec_time, iteration)
            
            # 调用DeepSeek API
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.deepseek_api_key}",
            }
            
            data = {
                "model": "deepseek-chat",
                "messages": [
                    {
                        "role": "system",
                        "content": "你是UAV轨迹优化专家，专注于PSO参数调优。返回JSON格式的优化参数。"
                    },
                    {
                        "role": "user", 
                        "content": prompt
                    }
                ],
                "temperature": 0.7,
                "max_tokens": 1000
            }
            
            response = requests.post(
                "https://api.deepseek.com/v1/chat/completions",
                headers=headers,
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                self.log_print(f"🤖 DeepSeek响应: {content}")
                
                # 解析JSON响应
                new_params = self._parse_deepseek_response(content, current_params)
                return new_params
            else:
                self.log_print(f"❌ DeepSeek API调用失败: {response.status_code}")
                return self._fallback_optimize(current_params, current_sumrate)
                
        except Exception as e:
            self.log_print(f"❌ DeepSeek API调用异常: {e}")
            return self._fallback_optimize(current_params, current_sumrate)
    
    def _build_optimization_prompt(self, current_params, current_sumrate, exec_time, iteration):
        """构建优化提示词"""
        performance_status = "高性能" if current_sumrate >= 400 else \
                           "中等性能" if current_sumrate >= 350 else "低性能"
        
        prompt = f"""
UAV轨迹优化PSO参数智能调优 - 第{iteration}轮

当前状态:
- SumRate: {current_sumrate:.4f} (目标: {self.target_sumrate})
- 性能状态: {performance_status}
- 执行时间: {exec_time:.1f}秒

当前参数:
{json.dumps(current_params['PSO'], indent=2, ensure_ascii=False)}

优化指导:
1. 目标: 提升SumRate至{self.target_sumrate}以上
2. 参数范围: numParticles[30-100], inertia_weight[0.4-0.9], c1/c2[1.0-2.5], k1-k4[0.05-2.0]
3. 调整策略: 根据性能状态进行相应调整

请返回优化后的PSO参数JSON:
```json
{{
  "PSO": {{
    "maxIter": 100,
    "numParticles": {{调整后的值}},
    "inertia_weight": {{调整后的值}},
    "c1": {{调整后的值}},
    "c2": {{调整后的值}},
    "k1": {{调整后的值}},
    "k2": {{调整后的值}},
    "k3": {{调整后的值}},
    "k4": {{调整后的值}}
  }}
}}
```
"""
        return prompt
    
    def _parse_deepseek_response(self, content, current_params):
        """解析DeepSeek响应"""
        try:
            # 尝试提取JSON
            json_match = content.find('```json')
            if json_match != -1:
                json_start = json_match + 7
                json_end = content.find('```', json_start)
                if json_end != -1:
                    json_str = content[json_start:json_end].strip()
                    new_params = json.loads(json_str)
                    
                    # 验证参数
                    if self._validate_params(new_params):
                        return new_params
            
            # 如果JSON解析失败，返回备用参数
            return self._fallback_optimize(current_params, 0)
            
        except Exception as e:
            self.log_print(f"❌ 解析DeepSeek响应失败: {e}")
            return self._fallback_optimize(current_params, 0)
    
    def _validate_params(self, params):
        """验证参数范围"""
        try:
            pso = params['PSO']
            bounds = {
                'numParticles': (30, 100),
                'inertia_weight': (0.4, 0.9),
                'c1': (1.0, 2.5),
                'c2': (1.0, 2.5),
                'k1': (0.05, 2.0),
                'k2': (0.05, 2.0),
                'k3': (0.05, 2.0),
                'k4': (0.05, 2.0)
            }
            
            for param, (min_val, max_val) in bounds.items():
                if param in pso:
                    value = pso[param]
                    if not (min_val <= value <= max_val):
                        return False
            return True
        except:
            return False
    
    def _fallback_optimize(self, current_params, current_sumrate):
        """备用优化策略"""
        try:
            new_params = json.loads(json.dumps(current_params))  # 深拷贝
            pso = new_params['PSO']
            
            # 根据性能调整
            if current_sumrate >= 400:
                # 高性能微调
                pso['numParticles'] = max(30, min(100, int(pso['numParticles'] * 1.05)))
                pso['inertia_weight'] = max(0.4, min(0.9, pso['inertia_weight'] * 1.02))
            elif current_sumrate >= 350:
                # 中等性能调整  
                pso['numParticles'] = max(30, min(100, int(pso['numParticles'] * 1.1)))
                pso['c1'] = max(1.0, min(2.5, pso['c1'] * 1.1))
                pso['c2'] = max(1.0, min(2.5, pso['c2'] * 1.1))
            else:
                # 低性能大幅调整
                pso['numParticles'] = max(30, min(100, int(pso['numParticles'] * 1.2)))
                pso['inertia_weight'] = max(0.4, min(0.9, pso['inertia_weight'] * 0.8))
                pso['k1'] = max(0.05, min(2.0, pso['k1'] * 1.3))
                pso['k2'] = max(0.05, min(2.0, pso['k2'] * 1.3))
            
            return new_params
        except:
            return current_params
    
    async def run_auto_optimization(self):
        """运行基于MCP的自动优化"""
        self.log_print("�� 启动基于MCP架构的智能优化系统")
        self.log_print("=" * 60)
        
        # 连接MCP服务器
        if not await self.connect_mcp_servers():
            self.log_print("❌ MCP服务器连接失败，退出优化")
            return
        
        self.log_print("🚀 开始6轮智能优化循环")
        self.log_print(f"🎯 目标SumRate: {self.target_sumrate}")
        
        start_time = time.time()
        
        for iteration in range(1, self.max_iterations + 1):
            self.log_print(f"\n{'='*20} 第 {iteration}/{self.max_iterations} 轮优化 {'='*20}")
            
            # 加载当前参数
            params = self.load_params()
            if not params:
                self.log_print("❌ 参数加载失败，跳过此轮")
                continue
            
            # 运行优化
            iter_start_time = time.time()
            
            # 调用您配置的CVX求解器MCP服务
            matlab_output = await self.call_cvx_pso_solver(params)
            if not matlab_output:
                self.log_print("❌ CVX求解器调用失败，跳过此轮")
                continue
            
            # 提取结果
            sumrate = self.extract_sumrate_from_output(matlab_output)
            exec_time = time.time() - iter_start_time
            
            # 记录历史
            self.history.append({
                "iteration": iteration,
                "params": params,
                "sumrate": sumrate,
                "exec_time": exec_time,
                "timestamp": datetime.now().isoformat()
            })
            
            # 更新最佳结果
            if sumrate > self.best_sumrate:
                self.best_sumrate = sumrate
                self.best_params = params.copy()
                self.log_print(f"🏆 发现新的最佳结果! SumRate: {sumrate:.4f}")
            
            self.log_print(f"📊 第{iteration}轮结果: SumRate={sumrate:.4f}, 执行时间={exec_time:.1f}秒")
            
            # 检查是否达到目标
            if sumrate >= self.target_sumrate:
                self.log_print(f"🎉 达到目标SumRate {self.target_sumrate}! 优化完成!")
                break
            
            # 如果不是最后一轮，调用AI优化
            if iteration < self.max_iterations:
                self.log_print("🤖 调用DeepSeek AI进行参数优化...")
                new_params = await self.optimize_params_with_deepseek(
                    params, sumrate, exec_time, iteration
                )
                
                if new_params and self.save_params(new_params):
                    self.log_print("✅ AI优化参数已保存")
                else:
                    self.log_print("⚠️ AI优化失败，使用当前参数继续")
        
        # 优化完成总结
        total_time = time.time() - start_time
        self.log_print(f"\n{'='*60}")
        self.log_print("🎯 MCP架构优化完成!")
        self.log_print(f"⏱️ 总耗时: {total_time/3600:.1f}小时")
        self.log_print(f"🏆 最佳SumRate: {self.best_sumrate:.4f}")
        
        if self.best_sumrate >= self.target_sumrate:
            self.log_print(f"🎉 成功达到目标 {self.target_sumrate}!")
        else:
            self.log_print(f"📈 未达到目标 {self.target_sumrate}，但已尽力优化")

def print_system_info():
    """打印系统信息"""
    print("=" * 70)
    print("🚁 UAV轨迹优化自动参数调优系统 v3.0 (真正的MCP架构)")
    print("=" * 70)
    print("🏗️ MCP服务器架构:")
    print("- file_system.py: 文件读写MCP服务器 (您配置的)")
    print("- cvx_power_solver.py: MATLAB优化MCP服务器 (您配置的)")
    print("- main_mcp.py: MCP客户端，调用上述服务器")
    print("=" * 70)
    print("⚡ 优化策略:")
    print("- 目标: SumRate ≥ 420 自动停止")
    print("- 最大轮次: 6轮 (约18小时)")
    print("- AI智能优化: 每轮自动调用DeepSeek")
    print("- MCP架构: 使用您配置的服务器")
    print("=" * 70)

async def main():
    """主函数"""
    print_system_info()
    
    optimizer = MCPAutoOptimizer()
    
    try:
        await optimizer.run_auto_optimization()
    except KeyboardInterrupt:
        print("\n用户中断优化过程")
    except Exception as e:
        print(f"\n优化过程出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main()) 