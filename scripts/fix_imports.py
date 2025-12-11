#!/usr/bin/env python3
"""
Fix imports after restructuring
Converts v2.* imports to novax.* imports
"""

import os
import re
from pathlib import Path

# Import mapping
IMPORT_MAPPINGS = {
    # Core modules
    r'from v2\.core\.signals\.smc_generator import': 'from novax.core.signals import',
    r'from v2\.core\.signals import': 'from novax.core.signals import',
    r'from v2\.core\.risk\.manager import': 'from novax.core.risk import',
    r'from v2\.core\.risk\.calculator import': 'from novax.core.risk import',
    r'from v2\.core\.risk import': 'from novax.core.risk import',
    r'from v2\.core\.structure\.detector import': 'from novax.core.market_structure import',
    r'from v2\.core\.structure import': 'from novax.core.market_structure import',
    r'from v2\.core\.ob\.detector import': 'from novax.core.order_blocks import',
    r'from v2\.core\.ob import': 'from novax.core.order_blocks import',
    r'from v2\.core\.types import': 'from novax.core.types import',
    r'from v2\.core import': 'from novax.core import',
    
    # Config
    r'from v2\.config\.settings import': 'from novax.config.settings import',
    r'from v2\.config import': 'from novax.config import',
    
    # Production/Data
    r'from v2\.production\.data_feed import': 'from novax.data.feed import',
    r'from v2\.production\.cache import': 'from novax.data.cache import',
    r'from v2\.production\.database import': 'from novax.storage.database import',
    r'from v2\.production\.notifier import': 'from novax.notifications.telegram import',
    r'from v2\.production\.monitor import': 'from novax.monitoring.dashboard import',
    r'from v2\.production\.runner import': 'from novax.monitoring.runner import',
    r'from v2\.production import': 'from novax.monitoring import',
    
    # Backtesting
    r'from v2\.pipelines\.backtest\.backtester import': 'from novax.backtest.engine import',
    r'from v2\.pipelines\.backtest\.metrics import': 'from novax.backtest.metrics import',
    r'from v2\.pipelines\.backtest import': 'from novax.backtest import',
    
    # Generic v2 imports
    r'import v2\.': 'import novax.',
}

def fix_imports_in_file(file_path: Path) -> int:
    """
    Fix imports in a single file
    
    Returns:
        Number of replacements made
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        original_content = content
        replacements = 0
        
        # Apply all mappings
        for pattern, replacement in IMPORT_MAPPINGS.items():
            new_content, count = re.subn(pattern, replacement, content)
            if count > 0:
                content = new_content
                replacements += count
        
        # Write back if changed
        if content != original_content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✓ {file_path}: {replacements} imports fixed")
            return replacements
        
        return 0
        
    except Exception as e:
        print(f"✗ {file_path}: Error - {e}")
        return 0

def main():
    """Fix imports in all Python files"""
    print("🔧 Fixing imports in all Python files...\n")
    
    total_files = 0
    total_replacements = 0
    
    # Directories to process
    directories = [
        Path('novax'),
        Path('tests'),
        Path('scripts'),
    ]
    
    for directory in directories:
        if not directory.exists():
            continue
            
        print(f"📂 Processing {directory}/")
        
        # Find all Python files
        py_files = list(directory.rglob('*.py'))
        
        for py_file in py_files:
            replacements = fix_imports_in_file(py_file)
            if replacements > 0:
                total_files += 1
                total_replacements += replacements
        
        print()
    
    # Summary
    print("=" * 60)
    print(f"✅ Complete!")
    print(f"   Files modified: {total_files}")
    print(f"   Total replacements: {total_replacements}")
    print("=" * 60)

if __name__ == '__main__':
    main()
