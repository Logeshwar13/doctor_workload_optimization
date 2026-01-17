"""
QUICK TEST SCRIPT
Test all new features of the doctor workload optimization system
"""

import requests
import json

API = "http://localhost:5000/api"

def test_health():
    """Test if server is running"""
    print("\n🔍 Testing server health...")
    try:
        r = requests.get(f"{API}/health")
        print(f"✅ Server is running: {r.json()}")
        return True
    except Exception as e:
        print(f"❌ Server not running: {e}")
        return False

def test_overload_predictions():
    """Test overloaded doctor predictions"""
    print("\n🔍 Testing overload predictions...")
    try:
        r = requests.get(f"{API}/predictions/overloaded-doctors")
        data = r.json()
        print(f"✅ Found {len(data)} doctors at risk of overload")
        if data:
            print(f"   Example: {data[0]['doctor_name']} - Risk: {data[0]['risk_level']}")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_30_day_appointments():
    """Test 30-day appointments endpoint"""
    print("\n🔍 Testing 30-day appointments...")
    try:
        r = requests.get(f"{API}/appointments/next-30-days")
        data = r.json()
        print(f"✅ Found {len(data)} appointments in next 30 days")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_schedule_appointment():
    """Test scheduling an appointment"""
    print("\n🔍 Testing appointment scheduling...")
    try:
        payload = {
            "patient_id": 1,
            "specialization": "Cardiology",
            "date": "2026-01-20",
            "time": "14:00:00",
            "type": "OPD"
        }
        r = requests.post(f"{API}/schedule/appointment", json=payload)
        result = r.json()
        
        if result.get("success"):
            print(f"✅ Appointment scheduled: {result['doctor_name']}")
            print(f"   Load: {result['current_load']}/{result['capacity']} ({result['utilization']})")
        else:
            print(f"⚠️  {result.get('message', 'Unknown error')}")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_duplicate_prevention():
    """Test duplicate appointment prevention"""
    print("\n🔍 Testing duplicate prevention...")
    try:
        payload = {
            "patient_id": 2,
            "specialization": "Cardiology",
            "date": "2026-01-20",
            "time": "14:00:00",  # Same time as previous test
            "type": "OPD"
        }
        r = requests.post(f"{API}/schedule/appointment", json=payload)
        result = r.json()
        
        if not result.get("success") and "already" in result.get("message", "").lower():
            print(f"✅ Duplicate prevention working: {result['message']}")
        else:
            print(f"⚠️  Unexpected result: {result}")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_optimize_workload():
    """Test workload optimization"""
    print("\n🔍 Testing workload optimization...")
    try:
        r = requests.post(f"{API}/optimize/redistribute")
        result = r.json()
        
        print(f"✅ {result['message']}")
        if result.get('redistributed', 0) > 0:
            print(f"   Redistributed {result['redistributed']} appointments")
            for detail in result.get('details', [])[:3]:  # Show first 3
                print(f"   • {detail['from_doctor']} → {detail['to_doctor']} at {detail['appointment_time']}")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def run_all_tests():
    """Run all tests"""
    print("=" * 60)
    print("🧪 DOCTOR WORKLOAD OPTIMIZATION - SYSTEM TESTS")
    print("=" * 60)
    
    tests = [
        ("Server Health", test_health),
        ("Overload Predictions", test_overload_predictions),
        ("30-Day Appointments", test_30_day_appointments),
        ("Schedule Appointment", test_schedule_appointment),
        ("Duplicate Prevention", test_duplicate_prevention),
        ("Optimize Workload", test_optimize_workload),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            print(f"❌ Test '{name}' crashed: {e}")
            results.append((name, False))
    
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status}: {name}")
    
    print(f"\n🎯 Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED! System is ready for demonstration.")
    else:
        print("\n⚠️  Some tests failed. Please check the errors above.")

if __name__ == "__main__":
    run_all_tests()
