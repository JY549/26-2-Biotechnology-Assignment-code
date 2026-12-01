# 융합생명공학 보고서 계산 코드
# 뉴욕 옥상 수경재배 온실 (Gotham Greens Greenpoint) 질량 및 에너지 수지

import numpy as np
import matplotlib.pyplot as plt

plt.rcParams['font.family'] = ['Malgun Gothic', 'AppleGothic', 'Noto Sans CJK KR']
plt.rcParams['axes.unicode_minus'] = False

months = np.arange(1, 13)
days = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])

# 외기 온도 (NWS Central Park 1991-2020, F)
tmax_f = np.array([39.5, 42.2, 49.9, 61.8, 71.5, 79.7, 84.8, 83.4, 76.3, 64.5, 54.1, 44.4])
tmin_f = np.array([27.8, 29.6, 35.8, 45.6, 55.0, 64.4, 70.2, 68.9, 62.3, 51.4, 42.0, 33.9])
tmax = (tmax_f - 32) / 1.8
tmin = (tmin_f - 32) / 1.8
tmean = (tmax + tmin) / 2
t_day = (tmean + tmax) / 2
t_night = (tmean + tmin) / 2

# 일사량 (BNL, W/m2)
ghi = np.array([78.3, 114.4, 165.5, 208.5, 242.5, 260.4, 251.8, 232.1, 186.2, 133.5, 92.4, 67.0])
H = ghi * 86400 / 1e6  # MJ/m2/d

# 온실
A_f = 15000 * 0.092903
width = A_f / 50
A_c = 1.15 * A_f + 2 * (50 + width) * 4.5
V = A_f * 5.5
rho_cp = 1.2 * 1006

yield_kg = 100 * 907.185
pack = 4.5 * 0.0283495
price_el = 0.2097
price_gas = 11.47 / (1.037 * 293.07)  # $/kWh
fan_kWh = 0.10 * yield_kg


def energy(U_day=0.7*5.678263, U_night=0.4*5.678263, ach=1.0, tau=0.65, eff_led=2.7, eps=0.5):
    H_inf = rho_cp * V * ach / 3600
    UA_d = U_day * A_c + H_inf
    UA_n = U_night * A_c + H_inf

    dli_in = tau * ghi * 1.96 * 0.0864
    deficit = np.maximum(0, 17 - dli_in)
    led = deficit * 1e6 / eff_led / 3.6e6 * A_f * days  # kWh

    loss_n = UA_n * (19 - t_night) * 14 * 3600 / 3.6e6 * days
    loss_d = UA_d * (24 - t_day) * 10 * 3600 / 3.6e6 * days
    sun = eps * tau * H * A_f / 3.6 * days

    heat = np.maximum(0, loss_n - led) + np.maximum(0, loss_d - sun)
    excess = np.maximum(0, sun - loss_d)
    return dict(dli_in=dli_in, deficit=deficit, led=led, loss_n=loss_n,
                loss_d=loss_d, sun=sun, heat=heat, excess=excess, UA_d=UA_d, UA_n=UA_n)


def pack_cost(eff_heater=0.8, p_el=price_el, p_gas=price_gas, **kw):
    r = energy(**kw)
    cost = r['heat'].sum() / eff_heater * p_gas + (r['led'].sum() + fan_kWh) * p_el
    return cost / yield_kg * pack


r = energy()
heat, led, excess = r['heat'].sum(), r['led'].sum(), r['excess'].sum()

print('A_f = %.1f m2, A_c = %.1f m2, V = %.0f m3' % (A_f, A_c, V))
print('UA 주간 %.0f W/K, 야간 %.0f W/K' % (r['UA_d'], r['UA_n']))
print('1월: 야간손실 %.1f, 주간손실 %.1f, 태양열 %.1f, LED %.1f, 난방 %.1f MWh'
      % (r['loss_n'][0]/1e3, r['loss_d'][0]/1e3, r['sun'][0]/1e3, r['led'][0]/1e3, r['heat'][0]/1e3))
print('연간 난방 %.1f MWh, LED %.1f MWh, 잉여열 %.1f MWh' % (heat/1e3, led/1e3, excess/1e3))
print('1 kg당 난방 %.2f kWh (%.1f MJ), 가스 %.2f kWh, LED %.2f kWh'
      % (heat/yield_kg, heat/yield_kg*3.6, heat/0.8/yield_kg, led/yield_kg))

# 비용
c_gas = heat / 0.8 * price_gas
c_led = led * price_el
c_fan = fan_kWh * price_el
total = c_gas + c_led + c_fan
print('\n비용: 가스 $%.0f, LED $%.0f, 팬 $%.0f, 합계 $%.0f' % (c_gas, c_led, c_fan, total))
print('1 kg당 $%.3f, 팩당 %.2f센트' % (total/yield_kg, total/yield_kg*pack*100))
pv = 64858 * price_el
print('태양광 $%.0f 빼면 팩당 %.2f센트' % (pv, (total-pv)/yield_kg*pack*100))

# CO2
dm = yield_kg * 0.045
co2 = dm * 12/30 * 44/12
rate = co2 / 365 / 10
rho_co2 = 44 / (0.082057 * 297.15)
print('\nCO2 고정 %.0f kg/yr, 1 kg당 %.3f, 하루 %.1f kg, %.2f kg/h' % (co2, co2/yield_kg, co2/365, rate))
for ach in [0.5, 1.0, 1.5]:
    print('  환기 %.1f회/h -> %.0f ppm 감소' % (ach, rate / (rho_co2 * V * ach) * 1e6))

# 물
transp = ((1 - 0.5) * 0.65 * H * A_f * days).sum() / 2.45
product = yield_kg * 0.955
hot = t_day > 24
evap = r['excess'][hot].sum() * 3.6 / 2.45
print('\n증산 %.0f t, 수확물 %.0f t, 증발냉각 %.0f t' % (transp/1e3, product/1e3, evap/1e3))
print('1 kg당 %.1f L, 증발냉각 포함 %.1f L' % ((transp+product)/yield_kg, (transp+product+evap)/yield_kg))

# 환기량
for i in [3, 4, 8, 9]:
    q = r['excess'][i] / days[i] * 1000 / 10
    flow = q / (rho_cp * (24 - t_day[i]))
    print('%d월 환기 %.2f m3/s, %.1f회/h' % (i+1, flow, flow*3600/V))

# 운동량
print('\n작업자 운동에너지 %.0f J, 공기 운동량 %.0f kg m/s, 공기 운동에너지 %.0f J'
      % (25*0.5*70*1.4**2, 1.2*V*0.5, 0.5*1.2*V*0.5**2))

# 적정 가격
cost_kg = 7.63 + total / yield_kg
cost_pack = cost_kg * pack
print('\n생산원가 $%.2f/kg, 팩당 $%.3f, 에너지 비중 %.1f%%' % (cost_kg, cost_pack, total/yield_kg/cost_kg*100))
for s in [0.38, 0.25, 0.21]:
    print('  farm share %.0f%% -> 소매가 $%.2f' % (s*100, cost_pack/s))
print('  정가 $3.49일 때 farm share %.1f%%' % (cost_pack/3.49*100))

# 민감도
base = pack_cost()
cases = [
    ('조명 효율 3.4–1.7 µmol/J', dict(eff_led=3.4), dict(eff_led=1.7)),
    ('전기요금 ±30%', dict(p_el=price_el*0.7), dict(p_el=price_el*1.3)),
    ('온실 투과율 0.80–0.60', dict(tau=0.80), dict(tau=0.60)),
    ('가스요금 ±30%', dict(p_gas=price_gas*0.7), dict(p_gas=price_gas*1.3)),
    ('환기 및 누기 0.75–1.5 회/h', dict(ach=0.75), dict(ach=1.5)),
    ('야간 U값 (커튼) 1.7–2.8 W/m²K', dict(U_night=0.3*5.678263), dict(U_night=0.5*5.678263)),
    ('현열 비율 ε 0.6–0.4', dict(eps=0.6), dict(eps=0.4)),
]
print('\n민감도 (기준 %.2f센트)' % (base*100))
sens = []
for name, lo, hi in cases:
    a, b = pack_cost(**lo)*100, pack_cost(**hi)*100
    sens.append((name, a, b))
    print('  %s: %.1f ~ %.1f' % (name, a, b))

# 그림 1
fig, ax = plt.subplots(1, 2, figsize=(6.6, 2.25))
ax[0].plot(months, t_day, 'o-', color='#f47230', label='외기 (주간)')
ax[0].plot(months, t_night, 'o-', color='#257de0', label='외기 (야간)')
ax[0].axhline(24, color='#f47230', ls='--', lw=1)
ax[0].axhline(19, color='#257de0', ls='--', lw=1)
ax[0].set_xlabel('월')
ax[0].set_ylabel('온도 (°C)')
ax[0].set_title('(a) 외기 온도와 온실 설정 온도', loc='left', fontsize=9)
ax[0].legend(frameon=False, fontsize=7.5)
dli_out = ghi * 1.96 * 0.0864
ax[1].plot(months, dli_out, 'o-', color='gray', label='외부 DLI')
ax[1].plot(months, r['dli_in'], 'o-', color='#00b894', label='온실 내부 DLI (τ=0.65)')
ax[1].axhline(17, color='k', ls='--', lw=1)
ax[1].fill_between(months, r['dli_in'], 17, where=r['dli_in'] < 17, color='#f2a600', alpha=0.35, label='LED 보광 필요분')
ax[1].set_xlabel('월')
ax[1].set_ylabel('DLI (mol/m²/d)')
ax[1].set_title('(b) 일일 광량(DLI)', loc='left', fontsize=9)
ax[1].legend(frameon=False, fontsize=7, loc='upper left')
for a in ax:
    a.set_xticks(months)
    a.spines[['top', 'right']].set_visible(False)
plt.tight_layout()
plt.savefig('fig1.png', dpi=220)

# 그림 2
fig, a = plt.subplots(figsize=(6.6, 2.05))
w = 0.27
a.bar(months - w, r['heat']/1e3, w-0.03, color='#f47230', label='난방 열량 (가스)')
a.bar(months, r['led']/1e3, w-0.03, color='#257de0', label='LED 전력')
a.bar(months + w, r['excess']/1e3, w-0.03, color='#00b894', label='배출해야 할 잉여열')
a.set_xticks(months)
a.set_xlabel('월')
a.set_ylabel('MWh / 월')
a.legend(frameon=False, fontsize=7.5, ncol=3, loc='upper center', bbox_to_anchor=(0.5, 1.15))
a.spines[['top', 'right']].set_visible(False)
plt.tight_layout()
plt.savefig('fig2.png', dpi=220)

# 그림 3
sens.sort(key=lambda x: abs(x[2] - x[1]))
fig, a = plt.subplots(figsize=(6.6, 2.4))
for i, (name, lo, hi) in enumerate(sens):
    a.barh(i, lo - base*100, left=base*100, color='#257de0', height=0.6)
    a.barh(i, hi - base*100, left=base*100, color='#f47230', height=0.6)
    a.text(min(lo, hi) - 0.08, i, '%.1f' % min(lo, hi), va='center', ha='right', fontsize=7)
    a.text(max(lo, hi) + 0.08, i, '%.1f' % max(lo, hi), va='center', ha='left', fontsize=7)
a.axvline(base*100, color='k', lw=1)
a.set_yticks(range(len(sens)))
a.set_yticklabels([s[0] for s in sens], fontsize=7.5)
a.set_xlabel('4.5 oz 한 팩당 에너지 비용 (센트)')
a.set_xlim(base*100 - 3.2, base*100 + 4.2)
a.spines[['top', 'right']].set_visible(False)
plt.tight_layout()
plt.savefig('fig3.png', dpi=220)
