# 🚀 QUICK START - Demo Data Generation

## Step 1: Run the Data Generator

```bash
python data_generation/generate_demo_data.py
```

## Step 2: Choose Scenario

```
Choose a scenario:
1. Balanced Scenario (Today) - Normal workload distribution
2. Overload Scenario (Today) - Demonstrate optimization ⭐ RECOMMENDED
3. Weekly Appointments - Next 7 days data
4. Clear All Appointments
5. Exit

Enter choice (1-5): 2
```

**Choose Option 2** for your presentation!

## What You'll Get

### Overload Scenario Output:
```
📊 Generating OVERLOAD scenario for 2026-01-16
============================================================
🔴 OVERLOADED | Dr. Rajesh Kumar      | 30/25 patients | 120.0%
🟡 UNDERUTILIZED | Dr. Anita Desai    |  5/18 patients |  27.8%
🔴 OVERLOADED | Dr. Priya Sharma      | 28/20 patients | 140.0%
🟡 UNDERUTILIZED | Dr. Suresh Reddy   |  6/20 patients |  30.0%
🟢 NORMAL | Dr. Amit Patel            | 15/22 patients |  68.2%
...

✅ Generated 145 appointments (OVERLOAD scenario)

💡 Now you can click 'Optimize Now' to see the redistribution!
```

## Step 3: Refresh Your Dashboard

Open `frontend/index.html` and you'll see:
- **Overloaded Doctors: 2** (Red flag!)
- Workload table showing overloaded doctors
- Perfect for demonstrating the optimize button!

## Step 4: Click "Optimize Now" ⚡

Watch the magic happen:
- Appointments automatically redistributed
- Overloaded doctors → 0
- All doctors balanced!

---

## For Weekly Schedule Demo

1. **Generate weekly data:**
   - Run generator, choose Option 3

2. **Go to "Weekly Schedule" tab**

3. **Select start date** (today or any future date)

4. **Click "Generate Schedule"**

5. **See result:**
   ```
   ✅ Generated 63 shift assignments for week starting 2026-01-17
   Schedule Count: 63 shift assignments
   Week Starting: 2026-01-17
   ```

---

## Quick Commands

### Clear and Start Fresh
```bash
python data_generation/generate_demo_data.py
# Choose option 4 to clear
# Then choose option 2 for overload scenario
```

### Check What's in Database
```sql
-- Count appointments by doctor
SELECT 
    d.doctor_name,
    COUNT(*) as patients,
    d.max_patients_per_day,
    ROUND(COUNT(*)/d.max_patients_per_day*100, 1) as utilization
FROM appointments a
JOIN doctors d ON a.doctor_id = d.doctor_id
WHERE a.appointment_date = CURDATE()
GROUP BY d.doctor_id;
```

---

**You're all set for an impressive demo! 🎯**
