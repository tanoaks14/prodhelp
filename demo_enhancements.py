"""Demo script showing fuzzy matching and parameter validation features."""

import asyncio
from src.adapters.nerdgraph import NerdGraphAdapter
from src.adapters.splunk import SplunkAdapter


async def demo_fuzzy_matching():
    """Demonstrate fuzzy template matching with various query types."""
    print("=" * 70)
    print("FUZZY TEMPLATE MATCHING DEMO")
    print("=" * 70)
    
    adapter = NerdGraphAdapter()
    
    test_queries = [
        ("error rate", "Exact match - should work instantly"),
        ("show errors and failures", "Partial match - triggers fuzzy matching"),
        ("response times for my app", "Close match - should find response_time template"),
        ("deployment before after comparison", "Multi-word match - deployment template"),
        ("something completely random xyz", "No match - should show suggestions"),
    ]
    
    for query, description in test_queries:
        print(f"\n{description}")
        print(f"Query: \"{query}\"")
        print("-" * 70)
        
        template_name, params = adapter.match_template(query)
        
        if template_name:
            if params.get("_fuzzy_match"):
                confidence = params.get("_confidence", 0)
                print(f"[OK] Fuzzy Match: {template_name} (confidence: {confidence:.0%})")
            else:
                print(f"[OK] Exact Match: {template_name}")
        elif "_suggestions" in params:
            suggestions = params["_suggestions"]
            print("[X] No good match found. Suggestions:")
            for i, sug in enumerate(suggestions[:3], 1):
                print(f"  {i}. {sug['template']} ({sug['confidence']:.0%}) - {sug['description']}")
        else:
            print("[X] No match and no suggestions")


async def demo_parameter_validation():
    """Demonstrate parameter validation with type checking and ranges."""
    print("\n\n" + "=" * 70)
    print("PARAMETER VALIDATION DEMO")
    print("=" * 70)
    
    adapter = NerdGraphAdapter()
    templates = adapter.get_templates()
    
    # Test 1: Missing required parameter
    print("\n1. Missing Required Parameter")
    print("-" * 70)
    result = await adapter.generate_query("error rate", {})
    print(f"Query: 'error rate' with no app_name")
    print(f"Result: {result[:150]}...")
    
    # Test 2: Valid parameters
    print("\n2. Valid Parameters")
    print("-" * 70)
    result = await adapter.generate_query("error rate", {"app_name": "payment-api"})
    print(f"Query: 'error rate' with app_name='payment-api'")
    if "SELECT" in result:
        print(f"[OK] Valid NRQL generated: {result[:100]}...")
    else:
        print(f"Result: {result[:150]}...")
    
    # Test 3: Type validation (if template has type info)
    print("\n3. Type Validation")
    print("-" * 70)
    if "type" in templates["response_time"]["parameters"].get("limit", {}):
        errors = adapter.validate_parameters(
            templates["response_time"],
            {"app_name": "test", "limit": "not-a-number"}
        )
        if errors:
            print(f"[X] Type error detected:")
            for error in errors:
                print(f"  - {error}")
        else:
            print("[OK] No type errors (limit might accept strings)")
    else:
        print("ℹ Template doesn't have type validation for 'limit' parameter")
    
    # Test 4: Range validation
    print("\n4. Range Validation (Min/Max)")
    print("-" * 70)
    if "min" in templates["top_errors"]["parameters"].get("limit", {}):
        errors_low = adapter.validate_parameters(
            templates["top_errors"],
            {"app_name": "test", "limit": 0}
        )
        if errors_low:
            print(f"[X] Below minimum:")
            for error in errors_low:
                print(f"  - {error}")
    
    if "max" in templates["top_errors"]["parameters"].get("limit", {}):
        errors_high = adapter.validate_parameters(
            templates["top_errors"],
            {"app_name": "test", "limit": 10000}
        )
        if errors_high:
            print(f"[X] Above maximum:")
            for error in errors_high:
                print(f"  - {error}")
    
    if not ("min" in templates["top_errors"]["parameters"].get("limit", {}) or
            "max" in templates["top_errors"]["parameters"].get("limit", {})):
        print("ℹ Template doesn't have range validation for 'limit' parameter")


async def demo_combined_features():
    """Demonstrate fuzzy matching + validation working together."""
    print("\n\n" + "=" * 70)
    print("COMBINED FEATURES DEMO")
    print("=" * 70)
    
    adapter = NerdGraphAdapter()
    
    # Test: Fuzzy match with missing parameter
    print("\n1. Fuzzy Match + Missing Parameter")
    print("-" * 70)
    result = await adapter.generate_query("show response times", {})
    print(f"Query: 'show response times' (fuzzy) with no app_name")
    print(f"Result:\n{result[:300]}...")
    
    # Test: Fuzzy match with valid parameters
    print("\n2. Fuzzy Match + Valid Parameters")
    print("-" * 70)
    result = await adapter.generate_query(
        "show response times",
        {"app_name": "payment-api", "limit": 20}
    )
    print(f"Query: 'show response times' (fuzzy) with valid params")
    if "SELECT" in result:
        print(f"[OK] Generated:\n{result}")
    else:
        print(f"Result:\n{result}")


async def demo_splunk_features():
    """Demonstrate features work in Splunk adapter too."""
    print("\n\n" + "=" * 70)
    print("SPLUNK ADAPTER DEMO")
    print("=" * 70)
    
    adapter = SplunkAdapter()
    
    print("\n1. Exact Match")
    print("-" * 70)
    template_name, params = adapter.match_template("search for errors")
    print(f"Query: 'search for errors'")
    print(f"Match: {template_name}")
    
    print("\n2. Fuzzy Match")
    print("-" * 70)
    result = await adapter.generate_query("find error messages", {"index": "production"})
    print(f"Query: 'find error messages'")
    print(f"Result: {result[:150]}...")
    
    print("\n3. Parameter Validation")
    print("-" * 70)
    result = await adapter.generate_query("search errors", {})
    print(f"Query: 'search errors' (might need index or other params)")
    print(f"Result: {result[:150]}...")


async def main():
    """Run all demos."""
    await demo_fuzzy_matching()
    await demo_parameter_validation()
    await demo_combined_features()
    await demo_splunk_features()
    
    print("\n\n" + "=" * 70)
    print("DEMO COMPLETE")
    print("=" * 70)
    print("\nKey Features Demonstrated:")
    print("  [OK] Fuzzy template matching with similarity scoring")
    print("  [OK] Confidence levels for fuzzy matches")
    print("  [OK] Template suggestions when no good match")
    print("  [OK] Parameter type validation")
    print("  [OK] Parameter range validation (min/max)")
    print("  [OK] Missing required parameter detection")
    print("  [OK] Works across all adapters (New Relic, Splunk)")
    print("\nRun tests: pytest tests/test_fuzzy_matching.py -v")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
