#!/usr/bin/env python3
"""
UAV轨迹优化自动参数调优系统
支持实时显示MATLAB输出和DeepSeek AI优化
"""
import asyncio
import subprocess
import json
import re
import time
import os
import sys
import threading
import requests
from datetime import datetime
from queue import Queue, Empty


class AutoOptimizer:
    def __init__(self, deepseek_api_key="sk-44d96c78f0864041a656d10a7400cfdf"):
        self.deepseek_api_key = deepseek_api_key
        self.max_iterations = 6  # 设置为6轮优化
        self.target_sumrate = 420.0  # 目标sumrate，达到即停止
        self.improvement_threshold = 0.005
        self.params_file = "sca/input_params/params.json"
        self.log_file = "LLM.log"
        self.best_sumrate = 0.0
        self.best_params = None
        self.history = []

    def log_print(self, message):
        """打印并记录日志"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_message = f"[{timestamp}] {message}"
        print(log_message)
        sys.stdout.flush()  # 强制刷新输出

        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(log_message + "\n")
        except Exception as e:
            print(f"写入日志失败: {e}")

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

    def read_output_stream(self, stream, queue, prefix):
        """读取输出流的线程函数"""
        try:
            for line in iter(stream.readline, ''):
                if line:
                    queue.put((prefix, line.strip()))
            stream.close()
        except Exception as e:
            queue.put((prefix, f"读取流错误: {e}"))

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

    def _analyze_performance_trend(self):
        """分析性能趋势"""
        if len(self.history) < 2:
            return "首轮运行"
        
        recent_scores = [h['sumrate'] for h in self.history[-3:]]
        if len(recent_scores) >= 2:
            if recent_scores[-1] > recent_scores[-2]:
                improvement = recent_scores[-1] - recent_scores[-2]
                return f"上升+{improvement:.2f}"
            elif recent_scores[-1] < recent_scores[-2]:
                decline = recent_scores[-2] - recent_scores[-1]
                return f"下降-{decline:.2f}"
            else:
                return "停滞"
        return "数据不足"

    def _determine_strategy_focus(self, current_sumrate, improvement_ratio, iteration):
        """确定优化策略重点"""
        if current_sumrate >= 400:
            return "精细调优模式 - 接近目标,小幅优化确保稳定提升"
        elif 300 <= current_sumrate < 400:
            if improvement_ratio > 0.05:
                return "保持策略 - 当前方向有效,继续优化"
            else:
                return "平衡调整 - 适度调整探索利用平衡"
        elif 200 <= current_sumrate < 300:
            return "中等探索 - 需要更大改变突破瓶颈"
        else:
            return "大胆探索 - 当前参数效果不佳,需要显著变化"

    def run_matlab_code(self, use_test_version=False):
        """运行MATLAB代码 - 支持实时输出"""
        try:
            if use_test_version:
                self.log_print("🚀 开始运行MATLAB测试版本...")
                matlab_script = "MainExample_test.m"
                timeout = 300  # 5分钟
            else:
                self.log_print("🚀 开始运行MATLAB代码...")
                self.log_print("⚠️ 注意：MainExample.m需要约3小时运行时间，请耐心等待...")
                matlab_script = "MainExample.m"
                timeout = 14400  # 4小时

            # 切换到sca目录
            original_dir = os.getcwd()
            os.chdir("sca")

            # 启动MATLAB进程
            matlab_cmd = [
                "matlab", "-batch",
                f"run('{matlab_script}'); exit"
            ]

            start_time = time.time()
            self.log_print(f"⏰ 开始时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
            self.log_print("📺 === 开始实时显示MATLAB输出 ===")

            # 启动进程，实时获取输出
            process = subprocess.Popen(
                matlab_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True
            )

            # 创建队列来收集输出
            output_queue = Queue()

            # 启动线程来读取stdout和stderr
            stdout_thread = threading.Thread(
                target=self.read_output_stream,
                args=(process.stdout, output_queue, "MATLAB")
            )
            stderr_thread = threading.Thread(
                target=self.read_output_stream,
                args=(process.stderr, output_queue, "ERROR")
            )

            stdout_thread.daemon = True
            stderr_thread.daemon = True
            stdout_thread.start()
            stderr_thread.start()

            # 实时显示输出
            all_output = ""
            last_output_time = time.time()

            while True:
                try:
                    # 检查进程是否结束
                    if process.poll() is not None:
                        break

                    # 检查是否超时
                    current_time = time.time()
                    if current_time - start_time > timeout:
                        self.log_print("⏰ MATLAB运行超时，终止进程")
                        process.terminate()
                        break

                    # 获取输出
                    try:
                        prefix, line = output_queue.get_nowait()
                        if line:
                            # 实时显示
                            display_line = f"[{prefix}] {line}"
                            print(display_line)
                            sys.stdout.flush()

                            # 记录到日志
                            with open(self.log_file, "a", encoding="utf-8") as f:
                                f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {display_line}\n")

                            # 累积输出用于后续分析
                            all_output += line + "\n"
                            last_output_time = current_time

                    except Empty:
                        # 没有新输出，短暂休眠
                        time.sleep(0.1)

                        # 如果长时间没有输出，显示进度提示
                        if current_time - last_output_time > 300:  # 5分钟没有输出
                            elapsed = current_time - start_time
                            self.log_print(f"⏳ 运行中... 已耗时: {elapsed / 60:.1f}分钟 ({elapsed / 3600:.2f}小时)")
                            last_output_time = current_time

                except KeyboardInterrupt:
                    self.log_print("🛑 用户中断，终止MATLAB进程")
                    process.terminate()
                    break

            # 等待进程结束
            process.wait()
            exec_time = time.time() - start_time

            os.chdir(original_dir)

            self.log_print("📺 === MATLAB输出结束 ===")
            self.log_print(f"⏰ 结束时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")
            self.log_print(f"⏱️ 总执行时间: {exec_time / 3600:.2f}小时 ({exec_time:.1f}秒)")

            # 提取sumrate
            sumrate = self.extract_sumrate_from_output(all_output)
            self.log_print(f"📊 获得SumRate: {sumrate:.4f}")

            return sumrate, exec_time

        except Exception as e:
            self.log_print(f"❌ MATLAB运行失败: {e}")
            os.chdir(original_dir)
            return 0.0, 0

    async def optimize_params_with_deepseek(self, current_params, current_sumrate, exec_time, iteration):
        """使用DeepSeek API优化参数"""
        try:
            self.log_print("🤖 正在调用DeepSeek API优化参数...")

            # 构建历史记录信息
            history_info = ""
            if self.history:
                history_info = "历史优化记录:\n"
                for i, record in enumerate(self.history[-3:], 1):  # 只显示最近3次
                    history_info += f"  第{record['iteration']}次: SumRate={record['sumrate']:.4f}, 执行时间={record['exec_time'] / 3600:.2f}小时\n"

            # 计算优化趋势和性能指标
            performance_trend = self._analyze_performance_trend()
            distance_to_target = self.target_sumrate - current_sumrate
            improvement_ratio = (current_sumrate - self.best_sumrate) / max(self.best_sumrate, 1) if self.best_sumrate > 0 else 0
            
            # 根据当前状态选择优化策略
            strategy_focus = self._determine_strategy_focus(current_sumrate, improvement_ratio, iteration)

            prompt = f"""你是UAV轨迹优化PSO算法专家。目标：SumRate达到420+。当前第{iteration}轮，距离目标{distance_to_target:.1f}。

📊 当前状态分析：
- SumRate: {current_sumrate:.4f} (目标420+, {distance_to_target:.1f}差距)
- 性能变化: {performance_trend}
- 改进率: {improvement_ratio:.2%}
- 历史最佳: {self.best_sumrate:.4f}
- 执行时间: {exec_time/3600:.1f}h

🎯 优化策略重点: {strategy_focus}

📈 历史轨迹 (最近3次):
{history_info}

🔧 当前参数：{json.dumps(current_params['PSO'], ensure_ascii=False)}

🚀 高效优化原则：
1. **目标导向**: 优先提升SumRate，距离目标{distance_to_target:.1f}
2. **智能调节**: 
   - 探索vs利用平衡：inertia_weight控制(0.3-0.9)
   - 认知vs社会学习：c1,c2协调(0.5-2.5)  
   - 种群规模效率：numParticles权衡(20-80)
3. **权重优化**: k1,k2,k3,k4影响目标函数(0.1-2.0)

💡 专家决策逻辑：
- 若SumRate>400: 精细调优，小幅优化
- 若300<SumRate<400: 平衡探索，适度调整
- 若SumRate<300: 大胆探索，显著变化
- 执行时间>3h: 降低numParticles提效

返回JSON格式新参数(无maxIter)："""

            headers = {
                "Authorization": f"Bearer {self.deepseek_api_key}",
                "Content-Type": "application/json"
            }

            # 系统提示增强模型理解
            system_message = """你是专业的UAV轨迹优化PSO算法专家。你的任务是分析当前优化状态，并提供精准的参数调整建议。

核心目标：快速让SumRate达到420以上
关键原则：
1. 数据驱动决策 - 基于历史数据和趋势分析
2. 目标导向优化 - 每次调整都要有明确提升方向  
3. 效率优先 - 在保证性能的前提下控制计算时间
4. 稳定收敛 - 避免参数震荡,确保稳定提升

请根据提供的数据，给出最优的PSO参数配置。"""

            data = {
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,  # 降低随机性,更聚焦
                "max_tokens": 800,   # 减少token使用,加快响应
                "top_p": 0.8,       # 提高响应质量
                "frequency_penalty": 0.1  # 避免重复模式
            }

            response = requests.post(
                "https://api.deepseek.com/v1/chat/completions",
                headers=headers,
                json=data,
                timeout=30
            )

            if response.status_code == 200:
                result = response.json()
                content = result['choices'][0]['message']['content']

                self.log_print(f"🤖 DeepSeek响应: {content}")

                # 增强的JSON配置提取
                new_params = self._extract_json_params(content)
                if new_params:
                    self.log_print(f"✅ 成功解析新参数: {json.dumps(new_params, ensure_ascii=False)}")
                    
                    # 验证参数合理性
                    if self.validate_params(new_params):
                        return new_params
                    else:
                        self.log_print("⚠️ 参数验证失败，使用智能备用策略")
                        return self.fallback_optimize(current_params, current_sumrate)
                else:
                    self.log_print("❌ 未找到有效的JSON配置，使用智能备用策略")
                    return self.fallback_optimize(current_params, current_sumrate)
            else:
                self.log_print(f"❌ DeepSeek API调用失败: {response.status_code}")
                return self.fallback_optimize(current_params, current_sumrate)

        except Exception as e:
            self.log_print(f"❌ DeepSeek API调用异常: {e}")
            return self.fallback_optimize(current_params, current_sumrate)

    def validate_params(self, params):
        """验证参数合理性"""
        try:
            pso_params = params.get('PSO', {})

            # 检查必要参数
            required_params = ['numParticles', 'inertia_weight', 'c1', 'c2', 'k1', 'k2', 'k3', 'k4']
            for param in required_params:
                if param not in pso_params:
                    self.log_print(f"❌ 缺少必要参数: {param}")
                    return False

            # 检查参数范围
            if not (20 <= pso_params['numParticles'] <= 80):
                self.log_print(f"❌ numParticles超出范围: {pso_params['numParticles']}")
                return False

            if not (0.3 <= pso_params['inertia_weight'] <= 0.9):
                self.log_print(f"❌ inertia_weight超出范围: {pso_params['inertia_weight']}")
                return False

            for param in ['c1', 'c2']:
                if not (0.5 <= pso_params[param] <= 2.5):
                    self.log_print(f"❌ {param}超出范围: {pso_params[param]}")
                    return False

            for param in ['k1', 'k2', 'k3', 'k4']:
                if not (0.1 <= pso_params[param] <= 2.0):
                    self.log_print(f"❌ {param}超出范围: {pso_params[param]}")
                    return False

            # 确保没有maxIter参数
            if 'maxIter' in pso_params:
                self.log_print("⚠️ 检测到maxIter参数，将被移除")
                del pso_params['maxIter']

            return True

        except Exception as e:
            self.log_print(f"❌ 参数验证异常: {e}")
            return False

    def fallback_optimize(self, current_params, current_sumrate):
        """智能备用优化策略"""
        try:
            pso_params = current_params['PSO'].copy()
            self.log_print("🔧 启用智能备用优化策略")

            # 分析当前性能状态
            performance_level = self._get_performance_level(current_sumrate)
            trend = self._analyze_performance_trend()
            
            self.log_print(f"📊 性能分析: 等级={performance_level}, 趋势={trend}")

            # 根据性能等级采用不同策略
            if performance_level == "excellent":  # SumRate >= 400
                # 精细调优，小幅优化
                pso_params['inertia_weight'] *= 0.98
                pso_params['c1'] *= 1.02
                pso_params['c2'] *= 1.02
                # 微调权重参数
                for k in ['k1', 'k2', 'k3', 'k4']:
                    if k in pso_params:
                        pso_params[k] *= (1.0 + (0.05 * (1 if current_sumrate > self.best_sumrate else -1)))
                self.log_print("🎯 应用精细调优策略")

            elif performance_level == "good":  # 300 <= SumRate < 400
                if "上升" in trend:
                    # 保持当前方向，适度加强
                    pso_params['numParticles'] = min(80, pso_params['numParticles'] + 5)
                    pso_params['inertia_weight'] *= 0.95
                    pso_params['c1'] *= 1.1
                    pso_params['c2'] *= 1.1
                    self.log_print("📈 应用保持上升策略")
                else:
                    # 平衡调整，增加多样性
                    pso_params['inertia_weight'] = min(0.8, pso_params['inertia_weight'] * 1.15)
                    pso_params['c1'] = min(2.0, pso_params['c1'] * 1.1)
                    pso_params['c2'] = max(1.0, pso_params['c2'] * 0.9)
                    self.log_print("⚖️ 应用平衡调整策略")

            elif performance_level == "moderate":  # 200 <= SumRate < 300
                # 中等探索，调整关键参数
                pso_params['numParticles'] = min(70, int(pso_params['numParticles'] * 1.2))
                pso_params['inertia_weight'] = min(0.85, pso_params['inertia_weight'] * 1.2)
                # 调整权重参数以改变目标函数平衡
                for i, k in enumerate(['k1', 'k2', 'k3', 'k4']):
                    if k in pso_params:
                        adjustment_factor = 1.2 if i % 2 == 0 else 0.8
                        pso_params[k] *= adjustment_factor
                self.log_print("🔄 应用中等探索策略")

            else:  # SumRate < 200
                # 大胆探索，大幅调整
                pso_params['numParticles'] = min(80, int(pso_params['numParticles'] * 1.3))
                pso_params['inertia_weight'] = min(0.9, pso_params['inertia_weight'] * 1.3)
                pso_params['c1'] = min(2.5, pso_params['c1'] * 1.3)
                pso_params['c2'] = min(2.5, pso_params['c2'] * 1.3)
                # 权重参数随机化调整
                import random
                for k in ['k1', 'k2', 'k3', 'k4']:
                    if k in pso_params:
                        pso_params[k] *= random.uniform(0.5, 1.8)
                self.log_print("🚀 应用大胆探索策略")

            # 确保所有参数在合理范围内
            pso_params['numParticles'] = max(20, min(80, int(pso_params['numParticles'])))
            pso_params['inertia_weight'] = max(0.3, min(0.9, pso_params['inertia_weight']))
            pso_params['c1'] = max(0.5, min(2.5, pso_params['c1']))
            pso_params['c2'] = max(0.5, min(2.5, pso_params['c2']))
            
            for k in ['k1', 'k2', 'k3', 'k4']:
                if k in pso_params:
                    pso_params[k] = max(0.1, min(2.0, pso_params[k]))

            # 移除maxIter参数（如果存在）
            if 'maxIter' in pso_params:
                del pso_params['maxIter']

            self.log_print(f"✅ 备用优化完成，新参数: {json.dumps(pso_params, ensure_ascii=False)}")
            return {'PSO': pso_params}

        except Exception as e:
            self.log_print(f"❌ 备用优化失败: {e}")
            return current_params
    
    def _get_performance_level(self, sumrate):
        """获取性能等级"""
        if sumrate >= 400:
            return "excellent"
        elif sumrate >= 300:
            return "good"
        elif sumrate >= 200:
            return "moderate"
        else:
            return "poor"

    def _extract_json_params(self, content):
        """增强的JSON参数提取"""
        try:
            # 尝试多种JSON提取模式
            patterns = [
                r'\{[\s\S]*?"PSO"[\s\S]*?\}',  # 包含PSO的完整JSON
                r'\{[\s\S]*?\}',               # 任何JSON对象
                r'```json\s*(\{[\s\S]*?\})\s*```',  # markdown代码块
                r'```\s*(\{[\s\S]*?\})\s*```',      # 普通代码块
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, content, re.DOTALL)
                for match in matches:
                    try:
                        # 如果是元组，取第一个元素（来自捕获组）
                        json_str = match[0] if isinstance(match, tuple) else match
                        
                        # 清理JSON字符串
                        json_str = json_str.strip()
                        
                        # 尝试解析JSON
                        params = json.loads(json_str)
                        
                        # 检查是否包含PSO配置
                        if isinstance(params, dict):
                            if 'PSO' in params:
                                return params
                            elif all(key in params for key in ['numParticles', 'inertia_weight', 'c1', 'c2']):
                                # 如果直接是PSO参数，包装一下
                                return {'PSO': params}
                        
                    except (json.JSONDecodeError, IndexError, KeyError):
                        continue
                        
            # 如果所有模式都失败了，尝试手动提取数字参数
            self.log_print("🔧 尝试手动提取参数")
            manual_params = self._manual_extract_params(content)
            if manual_params:
                return manual_params
                
            return None
            
        except Exception as e:
            self.log_print(f"❌ JSON提取异常: {e}")
            return None

    def _manual_extract_params(self, content):
        """手动提取参数（备用方案）"""
        try:
            params = {}
            
            # 定义参数模式
            param_patterns = {
                'numParticles': r'numParticles["\s]*:[\s]*(\d+)',
                'inertia_weight': r'inertia_weight["\s]*:[\s]*([\d.]+)',
                'c1': r'c1["\s]*:[\s]*([\d.]+)',
                'c2': r'c2["\s]*:[\s]*([\d.]+)',
                'k1': r'k1["\s]*:[\s]*([\d.]+)',
                'k2': r'k2["\s]*:[\s]*([\d.]+)',
                'k3': r'k3["\s]*:[\s]*([\d.]+)',
                'k4': r'k4["\s]*:[\s]*([\d.]+)',
            }
            
            extracted_count = 0
            for param_name, pattern in param_patterns.items():
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    try:
                        value = float(match.group(1)) if param_name != 'numParticles' else int(match.group(1))
                        params[param_name] = value
                        extracted_count += 1
                    except ValueError:
                        continue
            
            # 如果提取到足够的参数，返回结果
            if extracted_count >= 4:  # 至少需要4个核心参数
                self.log_print(f"🔧 手动提取到{extracted_count}个参数")
                return {'PSO': params}
            
            return None
            
        except Exception as e:
            self.log_print(f"❌ 手动提取失败: {e}")
            return None

    async def run_auto_optimization(self):
        """运行自动优化循环"""
        self.log_print("🚀 开始自动超参数优化循环")
        self.log_print(f"🎯 目标: SumRate达到{self.target_sumrate}以上或完成{self.max_iterations}轮优化")
        self.log_print(f"⚠️ 注意：由于MainExample.m需要约3小时运行，总优化时间可能需要{self.max_iterations * 3}小时")

        # 读取初始参数
        params = self.load_params()
        if not params:
            self.log_print("❌ 无法加载初始参数，退出优化")
            return None

        # 移除maxIter参数（如果存在）
        if params and 'PSO' in params and 'maxIter' in params['PSO']:
            del params['PSO']['maxIter']
            self.save_params(params)
            self.log_print("✅ 已移除maxIter参数，该参数已在MATLAB代码中固定为100")

        for iteration in range(1, self.max_iterations + 1):
            self.log_print(f"\n🔄 === 迭代 #{iteration}/{self.max_iterations} ===")

            # 运行MATLAB代码
            sumrate, exec_time = self.run_matlab_code(use_test_version=False)

            # 记录结果
            self.history.append({
                'iteration': iteration,
                'sumrate': sumrate,
                'exec_time': exec_time,
                'params': params.copy()
            })

            # 更新最佳结果
            if sumrate > self.best_sumrate:
                self.best_sumrate = sumrate
                self.best_params = params.copy()
                self.log_print(f"🎉 发现新的最佳SumRate: {sumrate:.4f}")

            # 详细记录本次迭代结果
            self.log_print(f"\n📊 === 迭代 #{iteration} 详细结果 ===")
            self.log_print(f"🎯 SumRate: {sumrate:.4f} (目标: {self.target_sumrate})")
            self.log_print(f"⏱️ 执行时间: {exec_time / 3600:.2f}小时 ({exec_time:.1f}秒)")
            self.log_print(f"📋 当前超参数:")
            if params and 'PSO' in params:
                for key, value in params['PSO'].items():
                    self.log_print(f"  {key}: {value}")

            # 检查是否达到目标sumrate
            if sumrate >= self.target_sumrate:
                self.log_print(f"🎉 🎉 🎉 目标达成！SumRate({sumrate:.4f})已达到目标值({self.target_sumrate})")
                self.log_print(f"✅ 在第{iteration}轮优化中达到目标，提前结束优化")
                break

            # 如果不是最后一次迭代，优化参数
            if iteration < self.max_iterations:
                self.log_print(f"\n🔧 开始优化参数...")
                new_params = await self.optimize_params_with_deepseek(params, sumrate, exec_time, iteration)

                if new_params and self.save_params(new_params):
                    params = new_params
                    self.log_print("✅ 参数更新成功")
                else:
                    self.log_print("⚠️ 参数更新失败，继续使用当前参数")

            # 检查是否提前收敛
            if len(self.history) >= 2:
                recent_improvements = [h['sumrate'] for h in self.history[-2:]]
                if abs(recent_improvements[-1] - recent_improvements[-2]) < self.improvement_threshold:
                    self.log_print("✅ 检测到收敛，提前结束优化")
                    break

        # 输出最终结果
        self.log_print(f"\n🎉 === 自动优化完成 ===")
        self.log_print(f"🏆 最佳SumRate: {self.best_sumrate:.4f}")
        
        # 判断是否达到目标
        if self.best_sumrate >= self.target_sumrate:
            self.log_print(f"✅ 🎯 目标达成！最佳SumRate({self.best_sumrate:.4f})已超过目标值({self.target_sumrate})")
        else:
            self.log_print(f"⚠️ 未达到目标SumRate({self.target_sumrate})，当前最佳值为{self.best_sumrate:.4f}")
            self.log_print(f"📈 距离目标还差: {self.target_sumrate - self.best_sumrate:.4f}")
        
        self.log_print(f"📊 总共完成了{len(self.history)}轮优化")
        self.log_print(f"🎯 最佳参数配置:")
        if self.best_params and 'PSO' in self.best_params:
            for key, value in self.best_params['PSO'].items():
                self.log_print(f"  {key}: {value}")

        return self.best_params, self.best_sumrate

    def run_single_test(self, use_test_version=True):
        """运行单次测试"""
        self.log_print("🧪 开始单次测试")

        # 读取当前参数
        params = self.load_params()
        if not params:
            self.log_print("❌ 无法加载参数")
            return None

        # 运行MATLAB代码
        sumrate, exec_time = self.run_matlab_code(use_test_version=use_test_version)

        # 输出结果
        self.log_print(f"\n📊 测试结果:")
        self.log_print(f"🎯 SumRate: {sumrate:.4f}")
        self.log_print(f"⏱️ 执行时间: {exec_time / 3600:.2f}小时 ({exec_time:.1f}秒)")

        return sumrate, exec_time


async def main():
    """主函数"""
    print("🎯 UAV轨迹优化自动参数调优系统")
    print("=" * 60)
    print("1. 自动优化模式 - 自动运行MainExample.m并用DeepSeek优化参数")
    print("2. 单次测试模式 - 运行一次MainExample.m查看结果")
    print("3. 快速测试模式 - 使用MainExample_test.m快速测试")
    print("4. 交互式对话模式 - 原有的交互式对话功能")
    print("⚠️ 注意：选项1和2需要约3小时运行时间，但支持实时输出")
    print("=" * 60)

    choice = input("请输入选择 (1/2/3/4): ").strip()

    optimizer = AutoOptimizer()

    if choice == "1":
        # 自动优化模式
        print("\n⚠️ 重要提醒：")
        print("- 每次MATLAB运行需要约3小时")
        print("- 最多进行6轮优化（最长18小时）")
        print("- 如果SumRate达到420以上，会自动停止优化")
        print("- 您将看到实时的MATLAB输出")
        print("- DeepSeek会根据每次结果优化参数")
        print("- 可以随时按Ctrl+C中断")

        confirm = input("\n确认开始自动优化？(y/N): ").strip().lower()
        if confirm != 'y':
            print("❌ 用户取消操作")
            return

        result = await optimizer.run_auto_optimization()

        if result:
            best_params, best_sumrate = result
            print(f"\n🎉 自动优化完成!")
            print(f"最佳SumRate: {best_sumrate:.4f}")
            print(f"最佳参数配置: {json.dumps(best_params, indent=2, ensure_ascii=False)}")
        else:
            print("\n❌ 优化过程未能完成")

    elif choice == "2":
        # 单次测试模式
        print("\n🧪 单次测试模式")
        print("运行一次MainExample.m查看当前参数的效果")

        confirm = input("\n确认开始？(y/N): ").strip().lower()
        if confirm == 'y':
            result = optimizer.run_single_test(use_test_version=False)
            if result:
                sumrate, exec_time = result
                print(f"\n✅ 测试完成！SumRate: {sumrate:.4f}")
            else:
                print("\n❌ 测试失败")
        else:
            print("❌ 用户取消")

    elif choice == "3":
        # 快速测试模式
        print("\n⚡ 快速测试模式")
        print("使用MainExample_test.m进行快速测试")

        result = optimizer.run_single_test(use_test_version=True)
        if result:
            sumrate, exec_time = result
            print(f"\n✅ 快速测试完成！SumRate: {sumrate:.4f}")
        else:
            print("\n❌ 测试失败")

    elif choice == "4":
        # 交互式对话模式（原有功能）
        print("\n💬 进入交互式对话模式")
        print("这个模式保留了原有的交互式功能")
        print("您可以在这里进行参数调整和测试")

        # 这里可以添加原有的交互式对话逻辑
        # 为了简化，这里只是一个占位符
        print("交互式对话功能待实现...")

    else:
        print("❌ 无效选择")


if __name__ == "__main__":
    asyncio.run(main()) 