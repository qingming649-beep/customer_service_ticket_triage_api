import asyncio
import httpx
import json
from typing import Dict, Any

BASE_URL = "http://localhost:8000"


class APITester:
    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.client = httpx.AsyncClient(base_url=base_url)
        self.created_tickets = []

    async def close(self):
        await self.client.aclose()

    async def test_health_check(self):
        print("\n=== 测试健康检查 ===")
        response = await self.client.get("/health")
        print(f"状态码: {response.status_code}")
        print(f"响应: {response.json()}")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}
        print("✓ 健康检查通过")

    async def test_create_ticket(self, ticket_data: Dict[str, Any]) -> Dict[str, Any]:
        print("\n=== 测试创建工单 ===")
        print(f"输入数据: {json.dumps(ticket_data, ensure_ascii=False)}")
        response = await self.client.post("/tickets", json=ticket_data)
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        assert response.status_code == 201
        assert "ticket_id" in result
        self.created_tickets.append(result["ticket_id"])
        print("✓ 工单创建成功")
        return result

    async def test_get_ticket(self, ticket_id: str) -> Dict[str, Any]:
        print(f"\n=== 测试查询工单 {ticket_id} ===")
        response = await self.client.get(f"/tickets/{ticket_id}")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        assert response.status_code == 200
        assert result["ticket_id"] == ticket_id
        print("✓ 工单查询成功")
        return result

    async def test_list_tickets(self, params: Dict = None) -> Dict[str, Any]:
        print("\n=== 测试工单列表查询 ===")
        response = await self.client.get("/tickets", params=params or {})
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"总数: {result['total']}")
        print(f"工单数: {len(result['tickets'])}")
        assert response.status_code == 200
        print("✓ 工单列表查询成功")
        return result

    async def test_assign_ticket(self, ticket_id: str, group_name: str = None) -> Dict[str, Any]:
        print(f"\n=== 测试分配工单 {ticket_id} ===")
        params = {}
        if group_name:
            params["group_name"] = group_name
        
        response = await self.client.post(f"/tickets/{ticket_id}/assign", params=params)
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        assert response.status_code == 200
        assert result["assigned_group"] is not None
        print("✓ 工单分配成功")
        return result

    async def test_start_processing(self, ticket_id: str) -> Dict[str, Any]:
        print(f"\n=== 测试开始处理工单 {ticket_id} ===")
        response = await self.client.post(f"/tickets/{ticket_id}/start")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        assert response.status_code == 200
        assert result["status"] == "处理中"
        print("✓ 工单开始处理成功")
        return result

    async def test_resolve_ticket(self, ticket_id: str) -> Dict[str, Any]:
        print(f"\n=== 测试解决工单 {ticket_id} ===")
        response = await self.client.post(f"/tickets/{ticket_id}/resolve")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        assert response.status_code == 200
        assert result["status"] == "已解决"
        print("✓ 工单解决成功")
        return result

    async def test_close_ticket(self, ticket_id: str) -> Dict[str, Any]:
        print(f"\n=== 测试关闭工单 {ticket_id} ===")
        response = await self.client.post(f"/tickets/{ticket_id}/close")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"响应: {json.dumps(result, ensure_ascii=False, indent=2)}")
        assert response.status_code == 200
        assert result["status"] == "已关闭"
        print("✓ 工单关闭成功")
        return result

    async def test_classification(self, title: str, description: str = "") -> Dict[str, Any]:
        print("\n=== 测试分类引擎 ===")
        print(f"标题: {title}")
        print(f"描述: {description}")
        
        params = {"title": title, "description": description}
        response = await self.client.post("/classify/test", params=params)
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"分类结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        assert response.status_code == 200
        print("✓ 分类引擎测试成功")
        return result

    async def test_alerts(self) -> Dict[str, Any]:
        print("\n=== 测试预警列表 ===")
        response = await self.client.get("/alerts")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"预警数: {len(result)}")
        for alert in result[:3]:
            print(f"  - {alert['alert_id']}: {alert['description']} (状态: {'已处理' if alert['is_resolved'] else '待处理'})")
        assert response.status_code == 200
        print("✓ 预警列表查询成功")
        return result

    async def test_process_groups(self) -> Dict[str, Any]:
        print("\n=== 测试处理组列表 ===")
        response = await self.client.get("/process-groups")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"处理组数: {len(result)}")
        for group in result:
            print(f"  - {group['name']}: 负责{group['category']}类工单")
        assert response.status_code == 200
        print("✓ 处理组列表查询成功")
        return result

    async def test_statistics(self) -> Dict[str, Any]:
        print("\n=== 测试统计信息 ===")
        response = await self.client.get("/statistics/overview")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"工单总数: {result['tickets']['total']}")
        print(f"预警总数: {result['alerts']['total_alerts']}")
        print(f"活跃预警: {result['alerts']['active_alerts']}")
        assert response.status_code == 200
        print("✓ 统计信息查询成功")
        return result

    async def test_ticket_alerts(self, ticket_id: str) -> Dict[str, Any]:
        print(f"\n=== 测试工单 {ticket_id} 的预警 ===")
        response = await self.client.get(f"/tickets/{ticket_id}/alerts")
        print(f"状态码: {response.status_code}")
        result = response.json()
        print(f"预警数: {len(result)}")
        for alert in result:
            print(f"  - {alert['alert_id']}: {alert['description']}")
        assert response.status_code == 200
        print("✓ 工单预警查询成功")
        return result


async def run_all_tests():
    print("=" * 60)
    print("客服工单自动分流系统 API 测试")
    print("=" * 60)

    tester = APITester()

    try:
        await tester.test_health_check()
        await tester.test_process_groups()
        
        print("\n" + "=" * 60)
        print("测试场景1: 退款工单（普通流程）")
        print("=" * 60)
        
        refund_ticket = await tester.test_create_ticket({
            "user_id": "USER001",
            "title": "申请退款",
            "description": "我收到的商品有质量问题，想要申请全额退款",
            "source_channel": "官网",
            "priority": "中"
        })
        
        await tester.test_classification(
            title="申请退款",
            description="我收到的商品有质量问题，想要申请全额退款"
        )
        
        await tester.test_get_ticket(refund_ticket["ticket_id"])
        await tester.test_assign_ticket(refund_ticket["ticket_id"])
        await tester.test_start_processing(refund_ticket["ticket_id"])
        await tester.test_resolve_ticket(refund_ticket["ticket_id"])
        await tester.test_close_ticket(refund_ticket["ticket_id"])
        
        print("\n" + "=" * 60)
        print("测试场景2: 安全问题工单（触发预警）")
        print("=" * 60)
        
        security_ticket = await tester.test_create_ticket({
            "user_id": "USER002",
            "title": "账户被盗，有异常交易",
            "description": "今天早上发现我的账户有可疑交易，怀疑被盗用了，请求紧急处理",
            "source_channel": "APP",
            "priority": "紧急"
        })
        
        await tester.test_classification(
            title="账户被盗，有异常交易",
            description="今天早上发现我的账户有可疑交易，怀疑被盗用了"
        )
        
        await tester.test_ticket_alerts(security_ticket["ticket_id"])
        await tester.test_alerts()
        
        print("\n" + "=" * 60)
        print("测试场景3: 高优先级投诉（触发预警）")
        print("=" * 60)
        
        complaint_ticket = await tester.test_create_ticket({
            "user_id": "USER003",
            "title": "投诉客服态度恶劣",
            "description": "昨天打电话咨询问题，客服态度非常不好，完全不解决问题，我要投诉",
            "source_channel": "电话",
            "priority": "高"
        })
        
        await tester.test_classification(
            title="投诉客服态度恶劣",
            description="昨天打电话咨询问题，客服态度非常不好"
        )
        
        await tester.test_ticket_alerts(complaint_ticket["ticket_id"])
        
        print("\n" + "=" * 60)
        print("测试场景4: 物流查询工单")
        print("=" * 60)
        
        logistics_ticket = await tester.test_create_ticket({
            "user_id": "USER004",
            "title": "物流查询",
            "description": "我的订单已经发货3天了，但是查不到物流信息，快递单号也查不到",
            "source_channel": "微信",
            "priority": "中"
        })
        
        await tester.test_classification(
            title="物流查询",
            description="我的订单已经发货3天了，但是查不到物流信息"
        )
        
        print("\n" + "=" * 60)
        print("综合查询测试")
        print("=" * 60)
        
        await tester.test_list_tickets()
        await tester.test_list_tickets({"status": "已关闭"})
        await tester.test_list_tickets({"category": "安全"})
        await tester.test_statistics()
        
        print("\n" + "=" * 60)
        print("✅ 所有测试完成！")
        print("=" * 60)
        
        print(f"\n总共创建了 {len(tester.created_tickets)} 个工单:")
        for ticket_id in tester.created_tickets:
            print(f"  - {ticket_id}")

    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await tester.close()


if __name__ == "__main__":
    asyncio.run(run_all_tests())
