import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';

void main() => runApp(const AigentApp());

class AigentApp extends StatelessWidget {
  const AigentApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'Aigent Crypto',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          brightness: Brightness.dark,
          colorScheme: ColorScheme.fromSeed(
            seedColor: const Color(0xff54d6a0),
            brightness: Brightness.dark,
            surface: const Color(0xff151a2e),
          ),
          scaffoldBackgroundColor: const Color(0xff0c1020),
          useMaterial3: true,
        ),
        home: const DashboardPage(),
      );
}

class DashboardPage extends StatefulWidget {
  const DashboardPage({super.key});

  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  final _apiController = TextEditingController(text: 'http://127.0.0.1:8765');
  final _symbolController = TextEditingController(text: 'BTCUSDT');
  String _exchange = 'binance';
  String _interval = '15m';
  String _mode = 'signal';
  Map<String, dynamic>? _result;
  String? _error;
  bool _loading = false;

  @override
  void dispose() {
    _apiController.dispose();
    _symbolController.dispose();
    super.dispose();
  }

  Future<void> _analyze() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final symbol = _symbolController.text.trim().toUpperCase();
    final uri = Uri.parse('${_apiController.text.trim()}/api/signals').replace(
      queryParameters: {
        'symbol': symbol,
        'exchange': _exchange,
        'interval': _interval,
      },
    );
    final client = HttpClient();
    try {
      final request = await client.getUrl(uri);
      final response = await request.close();
      final body = await response.transform(utf8.decoder).join();
      final decoded = jsonDecode(body) as Map<String, dynamic>;
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw Exception(decoded['error'] ?? 'Request failed (${response.statusCode})');
      }
      if (!mounted) return;
      setState(() => _result = decoded);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = 'Cannot load analysis: $error');
    } finally {
      client.close();
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isLong = _result?['side'] == 'LONG';
    final color = isLong ? const Color(0xff54d6a0) : const Color(0xffff7787);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Aigent Crypto'),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: Chip(
              label: Text(_mode == 'paper' ? 'PAPER' : 'SIGNALS'),
              backgroundColor: _mode == 'paper'
                  ? const Color(0xfff0bd4e)
                  : const Color(0xff203b36),
            ),
          ),
        ],
      ),
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 960),
          child: ListView(
            padding: const EdgeInsets.all(20),
            children: [
              _card(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Market workspace',
                        style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold)),
                    const SizedBox(height: 16),
                    TextField(
                      controller: _apiController,
                      decoration: const InputDecoration(
                        labelText: 'Analysis service URL',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 12,
                      runSpacing: 12,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        SizedBox(
                          width: 180,
                          child: TextField(
                            controller: _symbolController,
                            textCapitalization: TextCapitalization.characters,
                            decoration: const InputDecoration(
                              labelText: 'Symbol',
                              hintText: 'BTCUSDT',
                              border: OutlineInputBorder(),
                            ),
                          ),
                        ),
                        _dropdown('Exchange', _exchange, ['binance', 'bybit'],
                            (value) => setState(() => _exchange = value)),
                        _dropdown('Timeframe', _interval,
                            ['1m', '5m', '15m', '30m', '1h', '4h', '1d'],
                            (value) => setState(() => _interval = value)),
                        _dropdown('Mode', _mode, ['signal', 'paper'],
                            (value) => setState(() => _mode = value)),
                        FilledButton.icon(
                          onPressed: _loading ? null : _analyze,
                          icon: const Icon(Icons.analytics_outlined),
                          label: Text(_loading ? 'Analyzing…' : 'Analyze'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    const Text(
                      'Live order execution is disabled. PAPER mode is a UI selection only in this starter build.',
                      style: TextStyle(color: Colors.amber),
                    ),
                  ],
                ),
              ),
              if (_error != null)
                _card(child: Text(_error!, style: const TextStyle(color: Colors.redAccent))),
              if (_result != null) ...[
                _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text('${_result!['symbol']} · ${_result!['interval']}',
                              style: const TextStyle(
                                  fontSize: 20, fontWeight: FontWeight.bold)),
                          Text(_result!['side'],
                              style: TextStyle(
                                  color: color,
                                  fontSize: 20,
                                  fontWeight: FontWeight.bold)),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text('Price  ${(_result!['price'] as num).toStringAsFixed(4)}'
                          '     Confidence  ${_result!['confidence']}%'),
                      const SizedBox(height: 16),
                      SizedBox(
                        height: 220,
                        child: CustomPaint(
                          painter: CandleChartPainter(
                            (_result!['candles'] as List<dynamic>)
                                .cast<Map<String, dynamic>>(),
                          ),
                          child: const SizedBox.expand(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      _indicatorRow('EMA 9', _result!['indicators']['ema_9']),
                      _indicatorRow('EMA 21', _result!['indicators']['ema_21']),
                      _indicatorRow('RSI 14', _result!['indicators']['rsi_14']),
                      _indicatorRow('MACD', _result!['indicators']['macd_line']),
                    ],
                  ),
                ),
                _card(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Analysis team',
                          style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 8),
                      for (final agent in (_result!['team'] as List<dynamic>))
                        ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          leading: const Icon(Icons.hub_outlined, color: Color(0xff54d6a0)),
                          title: Text(agent['agent'].toString()),
                          trailing: Text(agent['vote'].toString()),
                          subtitle: agent['reason'] == null
                              ? null
                              : Text(agent['reason'].toString()),
                        ),
                      Text(_result!['warning'].toString(),
                          style: const TextStyle(color: Colors.white70)),
                    ],
                  ),
                ),
              ],
              _card(
                child: const ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: Icon(Icons.chat_bubble_outline, color: Color(0xff54d6a0)),
                  title: Text('Assistant'),
                  subtitle: Text(
                    'Chat endpoint and AI-provider integration are not configured in this starter build.',
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _card({required Widget child}) => Card(
        margin: const EdgeInsets.only(bottom: 16),
        child: Padding(padding: const EdgeInsets.all(18), child: child),
      );

  Widget _dropdown(
    String label,
    String value,
    List<String> options,
    ValueChanged<String> onChanged,
  ) =>
      DropdownButton<String>(
        value: value,
        onChanged: (next) {
          if (next != null) onChanged(next);
        },
        items: [
          for (final option in options)
            DropdownMenuItem(value: option, child: Text('$label: $option')),
        ],
      );

  Widget _indicatorRow(String name, dynamic value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(name, style: const TextStyle(color: Colors.white70)),
            Text((value as num).toStringAsFixed(4)),
          ],
        ),
      );
}

class CandleChartPainter extends CustomPainter {
  CandleChartPainter(this.candles);

  final List<Map<String, dynamic>> candles;

  @override
  void paint(Canvas canvas, Size size) {
    if (candles.isEmpty) return;
    final lows = candles.map((item) => (item['low'] as num).toDouble()).toList();
    final highs = candles.map((item) => (item['high'] as num).toDouble()).toList();
    final minPrice = lows.reduce((a, b) => a < b ? a : b);
    final maxPrice = highs.reduce((a, b) => a > b ? a : b);
    final span = (maxPrice - minPrice).abs();
    final range = span == 0 ? 1.0 : span;
    final step = size.width / candles.length;
    final candleWidth = (step * 0.62).clamp(1.0, 12.0);
    final grid = Paint()
      ..color = const Color(0x14ffffff)
      ..strokeWidth = 1;
    for (var index = 1; index < 4; index++) {
      final y = size.height * index / 4;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), grid);
    }
    for (var index = 0; index < candles.length; index++) {
      final candle = candles[index];
      final open = (candle['open'] as num).toDouble();
      final close = (candle['close'] as num).toDouble();
      final high = (candle['high'] as num).toDouble();
      final low = (candle['low'] as num).toDouble();
      final x = step * (index + 0.5);
      final y = (price) => size.height - ((price - minPrice) / range * size.height);
      final color = close >= open ? const Color(0xff54d6a0) : const Color(0xffff7787);
      final paint = Paint()
        ..color = color
        ..strokeWidth = 1.2;
      canvas.drawLine(Offset(x, y(high)), Offset(x, y(low)), paint);
      final top = y(open < close ? close : open);
      final bottom = y(open < close ? open : close);
      canvas.drawRect(
        Rect.fromLTRB(x - candleWidth / 2, top, x + candleWidth / 2,
            bottom == top ? bottom + 1 : bottom),
        paint,
      );
    }
  }

  @override
  bool shouldRepaint(covariant CandleChartPainter oldDelegate) =>
      oldDelegate.candles != candles;
}
