from datetime import date, timedelta
from odoo import models, fields, api
from dateutil.relativedelta import relativedelta


class ConstructionPublicHoliday(models.Model):
    """
    Saudi public holidays (Eid al-Fitr, Eid al-Adha, etc.) configured by
    administrators. Two kinds of excluded days are recognised by the
    duration calculator:

      • Hard-coded annual exclusions:
          - Friday (weekend in KSA)
          - Founding Day (Feb 22)
          - National Day (Sep 23)

      • Records of THIS model — used for variable-date holidays such as
        Eid al-Fitr and Eid al-Adha which follow the Hijri calendar and
        therefore shift roughly 11 days earlier each Gregorian year.

    Adminsitrators populate this table once per year. Records are
    company-scoped, so multi-company tenants can keep separate holiday
    calendars.
    """
    _name = 'construction.public.holiday'
    _description = 'Construction Public Holiday (Saudi Calendar)'
    _order = 'date desc'

    name = fields.Char(string='Name', required=True, translate=True)
    date = fields.Date(string='Date', required=True, index=True)
    company_id = fields.Many2one(
        'res.company', string='Company',
        default=lambda self: self.env.company,
    )
    active = fields.Boolean(default=True)
    note = fields.Char(string='Note')

    _sql_constraints = [
        (
            'unique_holiday_per_company',
            'UNIQUE(date, company_id)',
            'A public holiday already exists for this date and company.',
        ),
    ]


class ConstructionSaudiCalendarMixin(models.AbstractModel):
    """
    Reusable helpers for any model that needs to compute durations while
    excluding Saudi non-working days.

    Models inherit this mixin to get:
      • _is_saudi_excluded_day(d)
      • _calculate_duration_with_exclusions(date_start, date_end)
      • _build_remaining_months_display(months, days)

    The mixin holds NO data of its own — it only adds methods. We use a
    mixin (rather than a free function) so subclasses can share the
    `self.env` context and respect company-specific holiday tables.
    """
    _name = 'construction.saudi.calendar.mixin'
    _description = 'Saudi Calendar Helper Mixin'

    # ─── Excluded-day primitives ────────────────────────────────────────
    def _is_saudi_excluded_day(self, d):
        """
        True when `d` is a Friday, Founding Day, National Day, or any
        configured public holiday for the current company.
        """
        if not d:
            return False
        # Friday is the weekend in KSA
        if d.weekday() == 4:
            return True
        # Hard-coded annual public holidays
        if (d.month == 2 and d.day == 22) or (d.month == 9 and d.day == 23):
            return True
        # Company-configured holidays (Eids, etc.)
        company_id = self.env.company.id
        domain = [
            ('date', '=', d),
            ('active', '=', True),
            '|',
            ('company_id', '=', False),
            ('company_id', '=', company_id),
        ]
        return bool(
            self.env['construction.public.holiday'].sudo().search_count(domain)
        )

    # ─── Months + days calculation ──────────────────────────────────────
    def _calculate_duration_with_exclusions(self, date_start, date_end):
        """
        Return (months, days) between two dates where:

          • months = number of FULL calendar months (relativedelta).
          • days   = WORKING days in the leftover (incomplete-month)
                     period, i.e. calendar days minus Fridays and any
                     Saudi public holiday found in that period.

        Examples:
          start=2024-01-01, end=2024-05-04 → (4, 3)*  (May 2-4, no Fri)
          start=2024-01-01, end=2024-02-01 → (1, 0)
          start=2024-01-02, end=2024-02-01 → (0, 26 working days in Jan 3..Feb 1)

        *assumes none of May 2-4 is a holiday and May 3 isn't a Friday.
        """
        if not date_start or not date_end or date_end < date_start:
            return (0, 0)
        delta = relativedelta(date_end, date_start)
        full_months = delta.years * 12 + delta.months
        # End-of-full-months boundary: leftover starts the day AFTER this.
        after_full = date_start + relativedelta(months=full_months)
        working = 0
        d = after_full + timedelta(days=1)
        while d <= date_end:
            if not self._is_saudi_excluded_day(d):
                working += 1
            d += timedelta(days=1)
        return (full_months, working)

    # ─── Display string ─────────────────────────────────────────────────
    def _build_remaining_months_display(self, months, days):
        """
        Format (months, days) → human-readable string.
        Examples: "4 months 3 days", "1 month", "12 days", "—".
        """
        months = int(months or 0)
        days = int(days or 0)
        if months <= 0 and days <= 0:
            return '—'
        parts = []
        if months > 0:
            parts.append(f'{months} {"month" if months == 1 else "months"}')
        if days > 0:
            parts.append(f'{days} {"day" if days == 1 else "days"}')
        return ' '.join(parts)
