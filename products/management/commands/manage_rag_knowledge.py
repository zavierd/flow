"""
RAG知识库管理命令

用法：
python manage.py manage_rag_knowledge --build
python manage.py manage_rag_knowledge --search "ROYANA_W800"
python manage.py manage_rag_knowledge --maintain
python manage.py manage_rag_knowledge --stats
"""

import json
from django.core.management.base import BaseCommand
from django.utils import timezone

from products.services.rag_knowledge_service import RAGKnowledgeService
from products.models import KnowledgeBase, KnowledgeEntry


class Command(BaseCommand):
    help = 'Manage RAG knowledge base system'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--build',
            action='store_true',
            help='Build knowledge base from existing data'
        )
        parser.add_argument(
            '--rebuild',
            action='store_true',
            help='Force rebuild knowledge base'
        )
        parser.add_argument(
            '--search',
            type=str,
            help='Search knowledge base with query'
        )
        parser.add_argument(
            '--maintain',
            action='store_true',
            help='Maintain knowledge base (cleanup, merge, etc.)'
        )
        parser.add_argument(
            '--stats',
            action='store_true',
            help='Show knowledge base statistics'
        )
        parser.add_argument(
            '--add-entry',
            action='store_true',
            help='Add a test knowledge entry'
        )
        parser.add_argument(
            '--kb-name',
            type=str,
            default='product_code_kb',
            help='Knowledge base name'
        )
        parser.add_argument(
            '--top-k',
            type=int,
            default=5,
            help='Number of search results to return'
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('🧠 RAG知识库管理系统')
        )
        
        kb_name = options['kb_name']
        rag_service = RAGKnowledgeService(kb_name)
        
        if options['build']:
            self.build_knowledge_base(rag_service, force_rebuild=False)
        
        elif options['rebuild']:
            self.build_knowledge_base(rag_service, force_rebuild=True)
        
        elif options['search']:
            self.search_knowledge_base(rag_service, options['search'], options['top_k'])
        
        elif options['maintain']:
            self.maintain_knowledge_base(rag_service)
        
        elif options['stats']:
            self.show_statistics(rag_service)
        
        elif options['add_entry']:
            self.add_test_entry(rag_service)
        
        else:
            self.show_help()
    
    def build_knowledge_base(self, rag_service: RAGKnowledgeService, force_rebuild: bool = False):
        """构建知识库"""
        self.stdout.write('\n=== 构建知识库 ===')
        
        if force_rebuild:
            self.stdout.write('🔄 强制重建知识库...')
        else:
            self.stdout.write('🏗️  构建知识库...')
        
        try:
            result = rag_service.build_knowledge_base(force_rebuild=force_rebuild)
            
            if result['success']:
                self.stdout.write(
                    self.style.SUCCESS(f'✅ 知识库构建成功！')
                )
                self.stdout.write(f'📊 总条目数: {result["total_entries"]}')
                self.stdout.write(f'📅 构建时间: {result["build_time"]}')
                
                self.stdout.write('\n📈 数据源统计:')
                for source, count in result['sources_processed'].items():
                    self.stdout.write(f'  - {source}: {count} 条')
                
            else:
                self.stdout.write(
                    self.style.ERROR(f'❌ 知识库构建失败: {result["error"]}')
                )
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 构建过程异常: {str(e)}')
            )
    
    def search_knowledge_base(self, rag_service: RAGKnowledgeService, query: str, top_k: int):
        """搜索知识库"""
        self.stdout.write(f'\n=== 搜索知识库: "{query}" ===')
        
        try:
            results = rag_service.search_knowledge(
                query=query,
                top_k=top_k,
                min_confidence=0.5,
                use_semantic_search=True
            )
            
            if results:
                self.stdout.write(f'🔍 找到 {len(results)} 个相关结果:')
                
                for i, result in enumerate(results, 1):
                    self.stdout.write(f'\n📋 结果 {i}:')
                    self.stdout.write(f'  ID: {result["entry_id"]}')
                    self.stdout.write(f'  输入模式: {result["input_pattern"]}')
                    self.stdout.write(f'  输出映射: {json.dumps(result["output_mapping"], ensure_ascii=False, indent=2)}')
                    self.stdout.write(f'  置信度: {result["confidence_score"]:.3f}')
                    self.stdout.write(f'  相似度: {result["similarity_score"]:.3f}')
                    self.stdout.write(f'  搜索类型: {result["search_type"]}')
                
            else:
                self.stdout.write('❌ 未找到相关结果')
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 搜索失败: {str(e)}')
            )
    
    def maintain_knowledge_base(self, rag_service: RAGKnowledgeService):
        """维护知识库"""
        self.stdout.write('\n=== 维护知识库 ===')
        
        try:
            result = rag_service.maintain_knowledge_base()
            
            if result['success']:
                self.stdout.write(
                    self.style.SUCCESS('✅ 知识库维护完成！')
                )
                
                maintenance_results = result['maintenance_results']
                self.stdout.write('\n🔧 维护结果:')
                
                if 'cleaned_low_quality' in maintenance_results:
                    count = maintenance_results['cleaned_low_quality']
                    self.stdout.write(f'  - 清理低质量条目: {count} 个')
                
                if 'merged_duplicates' in maintenance_results:
                    count = maintenance_results['merged_duplicates']
                    self.stdout.write(f'  - 合并重复条目: {count} 个')
                
                if maintenance_results.get('vector_index_rebuilt'):
                    self.stdout.write('  - 重建向量索引: 完成')
                
                if maintenance_results.get('stats_updated'):
                    self.stdout.write('  - 更新统计信息: 完成')
                
                self.stdout.write(f'📅 维护时间: {result["maintenance_time"]}')
                
            else:
                self.stdout.write(
                    self.style.ERROR(f'❌ 知识库维护失败: {result["error"]}')
                )
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 维护过程异常: {str(e)}')
            )
    
    def show_statistics(self, rag_service: RAGKnowledgeService):
        """显示统计信息"""
        self.stdout.write('\n=== 知识库统计信息 ===')
        
        try:
            kb = rag_service.knowledge_base
            
            self.stdout.write(f'📚 知识库名称: {kb.name}')
            self.stdout.write(f'📖 版本: {kb.version}')
            self.stdout.write(f'📝 描述: {kb.description}')
            self.stdout.write(f'📊 总条目数: {kb.total_entries}')
            self.stdout.write(f'⭐ 质量评分: {kb.quality_score:.2f}/100')
            self.stdout.write(f'🤖 嵌入模型: {kb.embedding_model}')
            self.stdout.write(f'📏 分块大小: {kb.chunk_size}')
            self.stdout.write(f'🔄 重叠大小: {kb.overlap_size}')
            self.stdout.write(f'📅 创建时间: {kb.created_at}')
            self.stdout.write(f'🔄 更新时间: {kb.updated_at}')
            
            # 条目统计
            entries = kb.entries.all()
            if entries.exists():
                self.stdout.write('\n📈 条目统计:')
                
                # 按来源类型统计
                from django.db.models import Count
                source_stats = entries.values('source_type').annotate(
                    count=Count('id')
                ).order_by('-count')
                
                self.stdout.write('  按来源类型:')
                for stat in source_stats:
                    self.stdout.write(f'    - {stat["source_type"]}: {stat["count"]} 条')
                
                # 质量统计
                high_quality = entries.filter(confidence_score__gte=0.8).count()
                medium_quality = entries.filter(confidence_score__gte=0.6, confidence_score__lt=0.8).count()
                low_quality = entries.filter(confidence_score__lt=0.6).count()
                
                self.stdout.write('  按质量分布:')
                self.stdout.write(f'    - 高质量 (≥0.8): {high_quality} 条')
                self.stdout.write(f'    - 中等质量 (0.6-0.8): {medium_quality} 条')
                self.stdout.write(f'    - 低质量 (<0.6): {low_quality} 条')
                
                # 验证统计
                verified_count = entries.filter(human_verified=True).count()
                self.stdout.write(f'  人工验证: {verified_count} 条')
                
                # 向量统计
                with_vectors = entries.filter(embedding_vector__isnull=False).count()
                self.stdout.write(f'  包含向量: {with_vectors} 条')
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 获取统计信息失败: {str(e)}')
            )
    
    def add_test_entry(self, rag_service: RAGKnowledgeService):
        """添加测试条目"""
        self.stdout.write('\n=== 添加测试条目 ===')
        
        try:
            test_entries = [
                {
                    'input_pattern': 'ROYANA_W800_H600_D350_TEST',
                    'output_mapping': {
                        'standardized_code': 'STD_W800_H600_D350',
                        'category': '地柜',
                        'brand': 'ROYANA',
                        'width': 800,
                        'height': 600,
                        'depth': 350
                    },
                    'context_data': {
                        'test_entry': True,
                        'created_by': 'management_command'
                    }
                },
                {
                    'input_pattern': 'ROYANA_W600_H800_D350_TEST',
                    'output_mapping': {
                        'standardized_code': 'STD_W600_H800_D350',
                        'category': '吊柜',
                        'brand': 'ROYANA',
                        'width': 600,
                        'height': 800,
                        'depth': 350
                    },
                    'context_data': {
                        'test_entry': True,
                        'created_by': 'management_command'
                    }
                }
            ]
            
            for i, entry_data in enumerate(test_entries, 1):
                entry = rag_service.add_knowledge_entry(
                    input_pattern=entry_data['input_pattern'],
                    output_mapping=entry_data['output_mapping'],
                    source_type='manual_input',
                    context_data=entry_data['context_data'],
                    confidence_score=0.9
                )
                
                self.stdout.write(f'✅ 添加测试条目 {i}: {entry.id}')
            
            self.stdout.write(
                self.style.SUCCESS(f'🎉 成功添加 {len(test_entries)} 个测试条目')
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 添加测试条目失败: {str(e)}')
            )
    
    def show_help(self):
        """显示帮助信息"""
        self.stdout.write('\n=== RAG知识库管理命令帮助 ===')
        self.stdout.write('')
        self.stdout.write('可用操作:')
        self.stdout.write('  --build          构建知识库')
        self.stdout.write('  --rebuild        强制重建知识库')
        self.stdout.write('  --search "query" 搜索知识库')
        self.stdout.write('  --maintain       维护知识库')
        self.stdout.write('  --stats          显示统计信息')
        self.stdout.write('  --add-entry      添加测试条目')
        self.stdout.write('')
        self.stdout.write('可选参数:')
        self.stdout.write('  --kb-name NAME   指定知识库名称 (默认: product_code_kb)')
        self.stdout.write('  --top-k N        搜索结果数量 (默认: 5)')
        self.stdout.write('')
        self.stdout.write('使用示例:')
        self.stdout.write('  python manage.py manage_rag_knowledge --build')
        self.stdout.write('  python manage.py manage_rag_knowledge --search "ROYANA_W800"')
        self.stdout.write('  python manage.py manage_rag_knowledge --stats')
