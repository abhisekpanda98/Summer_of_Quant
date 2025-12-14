import pandas as pd
import numpy as np
import talib as tb
import pandas_ta as ta
from backtester import BackTester
from scipy.stats import linregress


def process_data(data):
    """
    Process the input data and return a dataframe with all the necessary indicators and data for making signalss.

    Parameters:
    data (pandas.DataFrame): The input data to be processed.

    Returns:
    pandas.DataFrame: The processed dataframe with all the necessary indicators and data.
    """
    # Genereate the necessary indicators here
    data['ATR'] = ta.atr(data['high'], data['low'], data['close'], length = 14)
    for i in range(len(data)):
      data.loc[i,'num']=i
    data['log']=np.log10(data['close'])
    data['pct_change'] = data['close'].pct_change()
    data['slope']=np.NaN
    for i in range(30,len(data)):
      data.loc[i, "slope"] = 100*linregress(data['num'][i-30:i], data['log'][i-30:i])[0]
    return data


def strat(data):
    """
    Create a strategy based on indicators or other factors.

    Parameters:
    - data: DataFrame
        The input data containing the necessary columns for strategy creation.

    Returns:
    - DataFrame
        The modified input data with an additional 'signals' column representing the strategy signals.
    """
    data['trade_type'] = "HOLD"
    data['signals'] = 0
    trailing_stop = 0
    target=0
    trailing_stop_multiplier=2
    position = 0 # Variable to keep track of the current position (0 = no position, 1 = long, -1 = short)
    for i in range(31, len(data)):
      if position == 0:
        if data.loc[i,'slope']<-0.3+0.04:#Mean-Std
          data.loc[i, 'signals'] = -1
          position = -1
          data.loc[i, 'trade_type'] = "SHORT"
          trailing_stop = data.loc[i,'close'] + (data.iloc[i]["ATR"] * trailing_stop_multiplier)
          # target=data.loc[i,'close'] - (data.iloc[i]["ATR"] * trailing_stop_multiplier)
        elif data.loc[i,'slope']>0.3+0.04:#Mean+Std
          data.loc[i, 'signals'] = 1 # Buy signal
          position = 1 # Update the position to keep track of the current position
          data.loc[i, 'trade_type'] = "LONG"
          trailing_stop = data.loc[i,'close'] - (data.iloc[i]["ATR"] * trailing_stop_multiplier)
          # target=data.loc[i,'close'] - (data.iloc[i]["ATR"] * trailing_stop_multiplier)

      elif position == 1:
        if data.iloc[i]["close"] < trailing_stop:
            data.loc[i, 'signals'] = -1
            position = 0
            data.loc[i, 'trade_type'] = 'CLOSE'
        else: # Update the trailing stop
            trailing_stop = max(trailing_stop, data.iloc[i]["close"] - (data.iloc[i]["ATR"] * trailing_stop_multiplier))

      elif position == -1:
        if data.iloc[i]["close"] > trailing_stop :
            data.loc[i, 'signals'] = 1
            position = 0
            data.loc[i, 'trade_type'] = 'CLOSE'
        else: # Update the trailing stop
            trailing_stop = min(trailing_stop, data.iloc[i]["close"] + (data.iloc[i]["ATR"] * trailing_stop_multiplier))
    return data

def main():
    data = pd.read_csv("BTC_2019_2023_1d.csv")
    processed_data = process_data(data) # process the data
    result_data = strat(processed_data) # Apply the strategy
    csv_file_path = "final_data.csv" 
    result_data.to_csv(csv_file_path, index=False)

    bt = BackTester("BTC", signal_data_path="final_data.csv", master_file_path="final_data.csv", compound_flag=1)
    bt.get_trades(1000)

    # print trades and their PnL
    for trade in bt.trades: 
        print(trade)
        print(trade.pnl())

    # Print results
    stats = bt.get_statistics()
    for key, val in stats.items():
        print(key, ":", val)


    #Check for lookahead bias
    print("Checking for lookahead bias...")
    lookahead_bias = False
    for i in range(len(result_data)):
        if result_data.loc[i, 'signals'] != 0:  # If there's a signal
            temp_data = data.iloc[:i+1].copy()  # Take data only up to that point
            temp_data = process_data(temp_data) # process the data
            temp_data = strat(temp_data) # Re-run strategy
            if temp_data.loc[i, 'signals'] != result_data.loc[i, 'signals']:
                print(f"Lookahead bias detected at index {i}")
                lookahead_bias = True

    if not lookahead_bias:
        print("No lookahead bias detected.")

    # Generate the PnL graph
    bt.make_trade_graph()
    bt.make_pnl_graph()
    
if __name__ == "__main__":
    main()