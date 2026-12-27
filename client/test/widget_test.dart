import 'package:flutter_test/flutter_test.dart';
import 'package:new_app_ai_trader/main.dart';

void main() {
  testWidgets('dashboard renders its title and market workspace', (tester) async {
    await tester.pumpWidget(const AigentApp());

    expect(find.text('Aigent Crypto'), findsOneWidget);
    expect(find.text('Market workspace'), findsOneWidget);
  });
}
