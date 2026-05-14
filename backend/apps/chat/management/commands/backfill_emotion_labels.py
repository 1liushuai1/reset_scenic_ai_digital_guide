"""
历史数据情感标签回填命令。

用法:
    python manage.py backfill_emotion_labels [--dry-run]

选项:
    --dry-run  仅预览，不实际写入数据库。
"""

from django.core.management.base import BaseCommand
from apps.chat.models import Interaction
from apps.chat.views import label_emotion


class Command(BaseCommand):
    help = '回填所有 Interaction 记录的 emotion_label 字段'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='仅预览，不实际写入数据库',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        # 仅处理 input_content 不为空的记录
        qs = Interaction.objects.filter(input_content__isnull=False).exclude(input_content='')
        total = qs.count()

        self.stdout.write(f'共 {total} 条待处理的 Interaction 记录')
        if dry_run:
            self.stdout.write(self.style.WARNING('[预览模式] 不会实际写入数据库'))
        self.stdout.write('')

        updated = 0
        skipped = 0
        stats = {'positive': 0, 'negative': 0, 'neutral': 0, 'none': 0}

        for interaction in qs.iterator(chunk_size=500):
            label = label_emotion(interaction.input_content)

            if label is None:
                stats['none'] += 1
                skipped += 1
                continue

            stats[label] += 1

            old_label = interaction.emotion_label

            if not dry_run:
                interaction.emotion_label = label
                interaction.save(update_fields=['emotion_label'])

            updated += 1

            if updated % 100 == 0 or updated == 1:
                self.stdout.write(
                    f'  进度: {updated}/{total}  |  '
                    f'positive={stats["positive"]}  '
                    f'negative={stats["negative"]}  '
                    f'neutral={stats["neutral"]}  '
                    f'空输入={stats["none"]}'
                )

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            f'完成！共处理 {total} 条：更新 {updated} 条，跳过（空输入）{skipped} 条'
        ))
        self.stdout.write(f'  正面: {stats["positive"]}')
        self.stdout.write(f'  负面: {stats["negative"]}')
        self.stdout.write(f'  中性: {stats["neutral"]}')
        self.stdout.write(f'  空输入: {stats["none"]}')

        if dry_run:
            self.stdout.write('')
            self.stdout.write(self.style.WARNING('预览模式未实际写入，去掉 --dry-run 后重新运行即可生效。'))
