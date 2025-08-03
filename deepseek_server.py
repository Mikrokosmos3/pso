import json
import requests
import sys
import os

# 添加MCP相关模块的路径
try:
    from mcp.server.fastmcp import FastMCP
    from contextlib import asynccontextmanager
    from pydantic import BaseModel
except ImportError:
    print("警告: MCP模块未安装，请运行: pip install mcp")
    sys.exit(1)

class OptimizationRequest(BaseModel):
    current_params: dict
    current_sumrate: float
    exec_time: float
    iteration: int
    history: list = []

class DeepSeekController:
    def __init__(self, api_key="sk-44d96c78f0864041a656d10a7400cfdf"):
        self.api_key = api_key
        self.target_sumrate = 420.0
        
    def optimize_params_with_deepseek(self, request: OptimizationRequest):
        """使用DeepSeek API优化参数"""
        try:
            print(f"🚀 正在调用DeepSeek API进行智能参数优化...")
            
            # 构建优化提示词
            prompt = self._build_optimization_prompt(request)
            
            # 调用DeepSeek API
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            }
            
            # 动态调整AI参数
            temperature = min(0.7 + (request.iteration * 0.1), 1.0)
            max_tokens = min(1000 + (request.iteration * 200), 2000)
            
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
                "temperature": temperature,
                "max_tokens": max_tokens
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
                print(f"🤖 DeepSeek响应: {content}")
                
                # 解析JSON响应
                new_params = self._parse_deepseek_response(content, request.current_params)
                
                return {
                    "success": True,
                    "params": new_params,
                    "response": content,
                    "iteration": request.iteration
                }
            else:
                print(f"❌ DeepSeek API调用失败: {response.status_code}")
                return {
                    "success": False,
                    "error": f"API error: {response.status_code}",
                    "fallback_params": self._fallback_optimize(request.current_params, request.current_sumrate)
                }
                
        except Exception as e:
            print(f"❌ DeepSeek API调用异常: {e}")
            return {
                "success": False,
                "error": str(e),
                "fallback_params": self._fallback_optimize(request.current_params, request.current_sumrate)
            }
    
    def _build_optimization_prompt(self, request: OptimizationRequest):
        """构建优化提示词"""
        # 分析当前性能状态
        performance_status = "高性能" if request.current_sumrate >= 400 else \
                           "中等性能" if request.current_sumrate >= 350 else "低性能"
        
        # 计算趋势（如果有历史数据）
        trend_info = ""
        if len(request.history) >= 2:
            recent_trends = [h.get('sumrate', 0) for h in request.history[-3:]]
            if len(recent_trends) >= 2:
                if recent_trends[-1] > recent_trends[0]:
                    trend_info = "性能呈上升趋势，建议保守微调。"
                elif recent_trends[-1] < recent_trends[0]:
                    trend_info = "性能下降，需要调整策略。"
                else:
                    trend_info = "性能稳定，可尝试突破性调整。"
        
        prompt = f"""
UAV轨迹优化PSO参数智能调优 - 第{request.iteration}轮

当前状态:
- SumRate: {request.current_sumrate:.4f} (目标: {self.target_sumrate})
- 性能状态: {performance_status}
- 执行时间: {request.exec_time:.1f}秒
- {trend_info}

当前参数:
{json.dumps(request.current_params['PSO'], indent=2, ensure_ascii=False)}

优化指导:
1. 目标: 提升SumRate至{self.target_sumrate}以上
2. 参数范围: numParticles[30-100], inertia_weight[0.4-0.9], c1/c2[1.0-2.5], k1-k4[0.05-2.0]
3. 调整策略: 
   - 高性能(≥400): 微调5-10%
   - 中等性能(350-400): 调整10-20%  
   - 低性能(<350): 大幅调整20-30%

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
            print(f"❌ 解析DeepSeek响应失败: {e}")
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

# Define MCP lifespan context manager
@asynccontextmanager
async def lifespan(app: FastMCP):
    app.controller = DeepSeekController()
    print("DeepSeek optimizer started")
    try:
        yield
    finally:
        print("DeepSeek optimizer stopped")

# Create the FastMCP server
app = FastMCP(name="DeepSeekOptimizer", lifespan=lifespan)

@app.tool("optimize_parameters", "Use DeepSeek AI to optimize PSO parameters based on current performance")
async def optimize_parameters(request: OptimizationRequest) -> str:
    """使用DeepSeek AI优化PSO参数"""
    result = app.controller.optimize_params_with_deepseek(request)
    return json.dumps(result, ensure_ascii=False, indent=2)

# Run the server
if __name__ == "__main__":
    app.run() 