"""
清理过期会话：将 24 小时无活动的活跃会话自动标记为 ended
运行方式: python manage.py cleanup_sessions
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from apps.chat.models import Session


class Command(BaseCommand):
    help = '自动结束 24 小时无活动的会话'

    def add_arguments(self, parser):
        parser.add_argument(
            '--hours',
            type=int,
            default=24,
            help='超时小时数（默认 24）',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='仅显示将结束的会话，不实际执行',
        )

    def handle(self, *args, **options):
        hours = options['hours']
        dry_run = options['dry_run']
        cutoff = timezone.now() - timedelta(hours=hours)

        expired = Session.objects.filter(
            status='active',
            last_active__lt=cutoff
        )

        count = expired.count()

        if dry_run:
            self.stdout.write(f'[DRY RUN] 将结束 {count} 个超过 {hours} 小时无活动的会话:')
            for s in expired:
                self.stdout.write(f'  - {s.id} (用户: {s.user}, 最后活跃: {s.last_active})')
        else:
            updated = expired.update(
                status='ended',
                end_time=timezone.now()
            )
            self.stdout.write(f'已结束 {updated} 个超过 {hours} 小时无活动的会话')

        self.stdout.write(f'截止时间: {cutoff.strftime("%Y-%m-%d %H:%M:%S")}')
