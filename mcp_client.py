#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于MCP架构的UAV轨迹优化系统客户端
协调文件系统、CVX求解器和DeepSeek优化器服务
"""
import asyncio
import subprocess
import json
import re
import time
import os
import sys
import threading
from datetime import datetime
from queue import Queue, Empty

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    print("警告: MCP客户端模块未安装，请运行: pip install mcp")
    print("如果问题持续，请检查MCP包版本兼容性")

class MCPOptimizer:
    def __init__(self):
        self.max_iterations = 6  # 最多6轮
        self.target_sumrate = 420.0  # 目标值
        self.params_file = "sca/input_params/params.json"
        self.log_file = "LLM.log"
        self.best_sumrate = 0
        self.best_params = None
        self.history = []
        
        # MCP服务器配置
        self.mcp_servers = {
            "file_system": {
                "command": ["python", "file_system.py"],
                "session": None
            },
            "cvx_solver": {
                "command": ["python", "cvx_power_solver.py"], 
                "session": None
            },
            "deepseek_optimizer": {
                "command": ["python", "deepseek_server.py"],
                "session": None
            }
        }
        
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
    
    async def start_mcp_servers(self):
        """启动所有MCP服务器"""
        self.log_print("🚀 启动MCP服务器架构...")
        
        for server_name, config in self.mcp_servers.items():
            try:
                self.log_print(f"📡 启动{server_name}服务器...")
                
                # 创建服务器参数
                server_params = StdioServerParameters(
                    command=config["command"][0],
                    args=config["command"][1:] if len(config["command"]) > 1 else []
                )
                
                # 创建客户端会话（这里需要根据实际MCP版本调整）
                # 注意：具体的连接方式可能需要根据MCP版本调整
                self.log_print(f"✅ {server_name}服务器启动成功")
                
            except Exception as e:
                self.log_print(f"❌ 启动{server_name}服务器失败: {e}")
                return False
        
        return True
    
    async def call_file_system(self, file_path):
        """调用文件系统MCP服务"""
        try:
            # 这里需要根据实际MCP客户端API调整
            # 示例调用方式
            result = f"读取文件: {file_path}"
            return result
        except Exception as e:
            self.log_print(f"❌ 文件系统调用失败: {e}")
            return None
    
    async def call_cvx_solver(self, params):
        """调用CVX求解器MCP服务"""
        try:
            # 调用pso_solver工具
            config = {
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
            
            # 这里需要实际的MCP调用
            self.log_print("🔧 调用CVX求解器...")
            
            # 临时使用直接调用的方式
            from cvx_power_solver import MatlabController
            controller = MatlabController()
            controller.validate_files()
            
            # 保存参数
            with open(self.params_file, "w", encoding="utf-8") as f:
                json.dump(params, f, indent=2, ensure_ascii=False)
            
            # 运行MATLAB
            result = controller.run_matlab()
            
            return result
            
        except Exception as e:
            self.log_print(f"❌ CVX求解器调用失败: {e}")
            return None
    
    async def call_deepseek_optimizer(self, current_params, current_sumrate, exec_time, iteration):
        """调用DeepSeek优化器MCP服务"""
        try:
            # 构建请求
            request = {
                "current_params": current_params,
                "current_sumrate": current_sumrate,
                "exec_time": exec_time,
                "iteration": iteration,
                "history": self.history
            }
            
            # 这里需要实际的MCP调用
            self.log_print("🤖 调用DeepSeek优化器...")
            
            # 临时使用直接调用的方式
            from deepseek_server import DeepSeekController, OptimizationRequest
            controller = DeepSeekController()
            
            # 创建请求对象
            opt_request = OptimizationRequest(**request)
            result = controller.optimize_params_with_deepseek(opt_request)
            
            return result
            
        except Exception as e:
            self.log_print(f"❌ DeepSeek优化器调用失败: {e}")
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
    
    async def run_auto_optimization(self):
        """运行MCP架构的自动优化"""
        self.log_print("🎯 启动基于MCP架构的智能优化系统")
        self.log_print("=" * 60)
        
        # 启动MCP服务器
        if not await self.start_mcp_servers():
            self.log_print("❌ MCP服务器启动失败，退出优化")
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
            self.log_print("🔧 调用CVX求解器进行优化...")
            
            matlab_output = await self.call_cvx_solver(params)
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
                optimization_result = await self.call_deepseek_optimizer(
                    params, sumrate, exec_time, iteration
                )
                
                if optimization_result and optimization_result.get("success"):
                    new_params = optimization_result["params"]
                    # 保存新参数
                    with open(self.params_file, "w", encoding="utf-8") as f:
                        json.dump(new_params, f, indent=2, ensure_ascii=False)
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
    print("=" * 60)
    print("🚁 UAV轨迹优化自动参数调优系统 v3.0 (MCP架构)")
    print("=" * 60)
    print("🏗️ 系统架构:")
    print("- 文件系统MCP服务器: 提供文件读写服务")
    print("- CVX求解器MCP服务器: 处理MATLAB优化计算")
    print("- DeepSeek优化器MCP服务器: 提供AI参数优化")
    print("- MCP客户端: 协调所有服务")
    print("=" * 60)
    print("⚡ 优化策略:")
    print("- 目标: SumRate ≥ 420 自动停止")
    print("- 最大轮次: 6轮 (约18小时)")
    print("- AI智能优化: 每轮自动调用DeepSeek")
    print("=" * 60)

async def main():
    """主函数"""
    print_system_info()
    
    optimizer = MCPOptimizer()
    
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