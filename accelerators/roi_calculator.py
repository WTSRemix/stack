#!/usr/bin/env python3
import csv, sys
total=0
with open('accelerators/roi_calculator.csv','r') as f:
  r=csv.DictReader(f)
  for row in r:
    total += float(row['annualized_savings'])
print(f"Estimated annualized savings: ${total:,.0f}")
