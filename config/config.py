"""
环境配置文件

用于快速切换和管理不同环境的配置

使用方法：
1. 修改下面的 ENVIRONMENT 变量选择环境
2. 或在启动时通过环境变量指定：ENVIRONMENT=production python api.py
"""

import os
from pathlib import Path

# ============================================================================
# 🔧 环境选择（请根据需要修改）
# ============================================================================

# 可选值: "local"（本地开发）, "test"（测试）, "production"（生产）
# 建议开发时使用 "local"，正式部署时使用 "production"
ENVIRONMENT = os.getenv("ENVIRONMENT", "local")

print(f"当前环境: {ENVIRONMENT}")

# ============================================================================
# 📧 LLM模型配置
# ============================================================================

# 当前使用的模型名称
CURRENT_MODEL = "qwen3.5-35b-a3b"

# 各环境的模型配置
MODEL_CONFIGS = {
    "local": {
        "url": "http://ai.mysteeltech.com/compatible-mode/v1/aliyuncs",
        "model": "qwen3.5-35b-a3b",
        "api_key": "mysteel-e2e63f36-03e2-4e1e-aa1d-771e8b537f7f",
        "timeout": 300,           # 超时时间（秒）
        "max_tokens": 8192,      # 最大输出tokens
        "temperature": 0.0,      # 温度参数（越低越确定性）
        "enable_thinking": False, # 是否启用思考模式
    },
    "test": {
        "url": "http://ai.mysteeltech.com/compatible-mode/v1/aliyuncs",
        "model": "qwen3.5-35b-a3b",
        "api_key": "mysteel-e2e63f36-03e2-4e1e-aa1d-771e8b537f7f",
        "timeout": 300,
        "max_tokens": 8192,
        "temperature": 0.0,
        "enable_thinking": False,
    },
    "production": {
        "url": "http://ai.mysteeltech.com/compatible-mode/v1/aliyuncs",
        "model": "qwen3.5-35b-a3b",
        "api_key": "mysteel-fa469347-4672-4797-9647-004fbef7155d",
        "timeout": 300,
        "max_tokens": 8192,
        "temperature": 0.0,
        "enable_thinking": False,
    }
}

# ============================================================================
# ⚡ 并发控制配置
# ============================================================================

# 各环境的并发配置 (统一配置)
CONCURRENCY_CONFIGS = {
    "local": {
        "convert_concurrency": 25,   # 文档转换并发数
        "visual_concurrency": 25,     # 视觉解析并发数（LLM调用）
    },
    "test": {
        "convert_concurrency": 25,
        "visual_concurrency": 25,
    },
    "production": {
        "convert_concurrency": 25,
        "visual_concurrency": 25,
    }
}

# ============================================================================
# 🔄 重试配置
# ============================================================================

# 各环境的重试配置 (统一配置)
RETRY_CONFIGS = {
    "local": {
        "enable_retry": True,        # 是否启用重试
        "max_retries": 5,            # 最大重试次数
        "base_delay": 2.0,           # 基础延迟（秒）
        "max_delay": 30.0,           # 最大延迟（秒）
    },
    "test": {
        "enable_retry": True,        # 统一启用重试
        "max_retries": 5,
        "base_delay": 2.0,
        "max_delay": 30.0,
    },
    "production": {
        "enable_retry": True,        # 生产环境启用重试
        "max_retries": 5,
        "base_delay": 2.0,
        "max_delay": 30.0,
    }
}

# ============================================================================
# 🔗 URL改写规则（下载文件时自动替换）
# ============================================================================

# 格式: [(匹配模式, 替换为), ...]
# 按顺序依次匹配，命中第一个即替换
URL_REWRITE_RULES = [
    ("https://mfs.mysteelcdn.com/", "http://mfs.mysteelcdn.local/"),  # 内网环境才需要
]

# ============================================================================
# 📁 路径配置
# ============================================================================

# 各环境的路径配置
PATH_CONFIGS = {
    "local": {
        "data_dir": "data",
        "downloads_dir": "data/downloads",
        "cache_dir": "data/cache",
        "logs_dir": "data/logs",
    },
    "test": {
        "data_dir": "data",
        "downloads_dir": "data/downloads",
        "cache_dir": "data/cache",
        "logs_dir": "data/logs",
    },
    "production": {
        "data_dir": "data",
        "downloads_dir": "data/downloads",
        "cache_dir": "data/cache",
        "logs_dir": "data/logs",
    }
}

# ============================================================================
# 🔒 数据库配置（可选，当前未使用）
# ============================================================================

DATABASE_CONFIGS = {
    "local": {
        "enabled": False,
    },
    "test": {
        "enabled": False,
    },
    "production": {
        "enabled": False,
    }
}

# ============================================================================
# 🌐 Neo4j配置（可选，当前未使用）
# ============================================================================

NEO4J_CONFIGS = {
    "local": {
        "enabled": False,
    },
    "test": {
        "enabled": False,
    },
    "production": {
        "enabled": False,
    }
}

# ============================================================================
# 📊 API配置
# ============================================================================

API_CONFIGS = {
    "local": {
        "host": "0.0.0.0",
        "port": 8010,
        "workers": 5,              # 工作进程数
        "limit_concurrency": 200,  # 最大并发连接数
        "log_level": "info",
    },
    "test": {
        "host": "0.0.0.0",
        "port": 8011,             # 测试端口不同
        "workers": 5,
        "limit_concurrency": 200,
        "log_level": "info",
    },
    "production": {
        "host": "0.0.0.0",
        "port": 8010,
        "workers": 5,              # 生产环境多worker
        "limit_concurrency": 200,
        "log_level": "info",
    }
}

# ============================================================================
# 🛠️ 配置获取器
# ============================================================================

class EnvironmentConfig:
    """环境配置管理器"""

    def __init__(self, environment: str = None):
        """
        初始化配置管理器

        Args:
            environment: 环境名称，默认使用全局ENVIRONMENT
        """
        self.environment = environment or ENVIRONMENT

    @property
    def model_config(self) -> dict:
        """获取模型配置"""
        return MODEL_CONFIGS.get(self.environment, MODEL_CONFIGS["local"])

    @property
    def concurrency_config(self) -> dict:
        """获取并发配置"""
        return CONCURRENCY_CONFIGS.get(self.environment, CONCURRENCY_CONFIGS["local"])

    @property
    def retry_config(self) -> dict:
        """获取重试配置"""
        return RETRY_CONFIGS.get(self.environment, RETRY_CONFIGS["local"])

    @property
    def path_config(self) -> dict:
        """获取路径配置"""
        return PATH_CONFIGS.get(self.environment, PATH_CONFIGS["local"])

    @property
    def api_config(self) -> dict:
        """获取API配置"""
        return API_CONFIGS.get(self.environment, API_CONFIGS["local"])

    @property
    def database_config(self) -> dict:
        """获取数据库配置"""
        return DATABASE_CONFIGS.get(self.environment, DATABASE_CONFIGS["local"])

    @property
    def neo4j_config(self) -> dict:
        """获取Neo4j配置"""
        return NEO4J_CONFIGS.get(self.environment, NEO4J_CONFIGS["local"])

    @property
    def url_rewrite_config(self) -> list:
        """获取URL改写规则"""
        return URL_REWRITE_RULES

    def get_config(self, config_name: str) -> dict:
        """
        获取指定配置

        Args:
            config_name: 配置名称 (model/concurrency/retry/path/api/database/neo4j)

        Returns:
            配置字典
        """
        config_map = {
            "model": self.model_config,
            "concurrency": self.concurrency_config,
            "retry": self.retry_config,
            "path": self.path_config,
            "api": self.api_config,
            "database": self.database_config,
            "neo4j": self.neo4j_config,
            "url_rewrite": self.url_rewrite_config,
        }
        return config_map.get(config_name, {})

    def ensure_dirs(self):
        """确保所有需要的目录存在"""
        from pathlib import Path

        for dir_name, dir_path in self.path_config.items():
            if dir_name != "data_dir":  # data_dir 是父目录，不需要单独创建
                Path(dir_path).mkdir(parents=True, exist_ok=True)

    def print_current_config(self):
        """打印当前配置"""
        print(f"\n{'='*60}")
        print(f"当前环境配置: {self.environment.upper()}")
        print(f"{'='*60}")
        print(f"\n📧 模型配置:")
        print(f"  URL: {self.model_config['url']}")
        print(f"  模型: {self.model_config['model']}")
        print(f"  超时: {self.model_config['timeout']}秒")
        print(f"  最大tokens: {self.model_config['max_tokens']}")

        print(f"\n⚡ 并发配置:")
        print(f"  转换并发: {self.concurrency_config['convert_concurrency']}")
        print(f"  视觉解析并发: {self.concurrency_config['visual_concurrency']}")

        print(f"\n🔄 重试配置:")
        print(f"  启用重试: {self.retry_config['enable_retry']}")
        print(f"  最大重试: {self.retry_config['max_retries']}")

        print(f"\n📁 路径配置:")
        for key, value in self.path_config.items():
            print(f"  {key}: {value}")

        print(f"\n🌐 API配置:")
        print(f"  监听地址: {self.api_config['host']}:{self.api_config['port']}")
        print(f"  工作进程: {self.api_config['workers']}")

        print(f"\n{'='*60}\n")

    def switch_environment(self, new_environment: str):
        """
        切换环境

        Args:
            new_environment: 新环境名称 (local/test/production)
        """
        global ENVIRONMENT
        ENVIRONMENT = new_environment
        self.environment = new_environment
        print(f"已切换到环境: {new_environment}")


# ============================================================================
# 快捷函数
# ============================================================================

def get_config(environment: str = None) -> EnvironmentConfig:
    """获取环境配置"""
    return EnvironmentConfig(environment)


def get_current_environment() -> str:
    """获取当前环境"""
    return ENVIRONMENT


def set_environment(env: str):
    """设置环境"""
    global ENVIRONMENT
    ENVIRONMENT = env
    print(f"环境已设置为: {env}")


# ============================================================================
# 单例实例
# ============================================================================

_config_instance = None

def get_config_instance() -> EnvironmentConfig:
    """获取配置单例"""
    global _config_instance
    if _config_instance is None:
        _config_instance = EnvironmentConfig()
    return _config_instance


if __name__ == "__main__":
    # 测试：显示当前配置
    config = get_config_instance()
    config.print_current_config()

    # 测试：切换环境
    print("切换到 production 环境...")
    config.switch_environment("production")
    config.print_current_config()

    # 测试：获取特定配置
    print(f"当前模型的URL: {config.get_config('model')['url']}")
    print(f"当前并发数: {config.get_config('concurrency')['visual_concurrency']}")