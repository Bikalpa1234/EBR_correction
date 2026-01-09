import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

class EnergyBalanceCorrection:
    """
    Class to perform Energy Balance Residual (EBR) correction for LiCOR data
    following Mauder et al. (2013) methodology.
    """
    
    def __init__(self, file_path, G=0, latent_heat_vaporization=2.45):
        """
        Initialize the EBR correction class.
        
        Parameters:
        file_path (str): Path to Excel/CSV file containing LiCOR data
        G (float): Soil heat flux (W m⁻²), default = 0 if not available
        latent_heat_vaporization (float): Latent heat of vaporization (MJ kg⁻¹), default = 2.45
        """
        self.file_path = file_path
        self.G = G  # Soil heat flux
        self.lambda_v = latent_heat_vaporization  # MJ kg⁻¹
        self.data = None
        self.corrected_data = None
        self.correction_factor = None
        self.daily_stats = {}
        
    def load_data(self):
        """Load and prepare the data from Excel/CSV file."""
        try:
            # Try reading as Excel first, then CSV
            if self.file_path.endswith(('.xlsx', '.xls')):
                self.data = pd.read_excel(self.file_path)
            else:
                self.data = pd.read_csv(self.file_path)
            
            # Skip datetime parsing - just create simple time index
            # Assuming 144 data points for a single day (10-minute intervals)
            print(f"Data loaded successfully. Shape: {self.data.shape}")
            
            # Create simple time index (10-minute intervals starting from 00:00)
            n_points = len(self.data)
            time_minutes = [(i * 10) for i in range(n_points)]
            hours = [int(t // 60) for t in time_minutes]
            minutes = [int(t % 60) for t in time_minutes]
            
            # Create simple time labels for reference
            self.data['time_label'] = [f"{h:02d}:{m:02d}" for h, m in zip(hours, minutes)]
            self.data['time_minutes'] = time_minutes  # Minutes from midnight
            
            # Ensure numeric columns
            numeric_cols = ['ET', 'H', 'LE', 'Rn']
            for col in numeric_cols:
                if col in self.data.columns:
                    self.data[col] = pd.to_numeric(self.data[col], errors='coerce')
            
            print(f"Total data points: {len(self.data)}")
            print(f"Time range: {self.data['time_label'].iloc[0]} to {self.data['time_label'].iloc[-1]}")
            print(f"Expected for full day: 144 points (every 10 minutes)")
            
            # Show sample of data structure
            print("\nSample data:")
            print(self.data[['time_label', 'ET', 'H', 'LE', 'Rn']].head())
            
        except Exception as e:
            print(f"Error loading data: {e}")
            raise
    
    def filter_daytime_data(self, rn_threshold=20):
        """
        Filter data for daytime periods based on net radiation threshold.
        
        Parameters:
        rn_threshold (float): Net radiation threshold (W m⁻²), default = 20
        """
        # Filter for daytime periods with sufficient radiation
        daytime_mask = (self.data['Rn'] > rn_threshold) & \
                      (self.data['H'].notna()) & \
                      (self.data['LE'].notna()) & \
                      (self.data['Rn'].notna())
        
        self.daytime_data = self.data[daytime_mask].copy()
        
        print(f"\nDaytime filtering results:")
        print(f"  Total data points: {len(self.data)}")
        print(f"  Daytime points (Rn > {rn_threshold} W m⁻²): {len(self.daytime_data)}")
        
        if len(self.daytime_data) > 0:
            print(f"  Daytime period: {self.daytime_data['time_label'].iloc[0]} to {self.daytime_data['time_label'].iloc[-1]}")
            print(f"  Peak Rn: {self.daytime_data['Rn'].max():.1f} W m⁻²")
        
        if len(self.daytime_data) == 0:
            print("Warning: No daytime data found with the specified threshold!")
            print("Consider lowering the Rn threshold or check your data.")
            return False
        
        return True
    
    def calculate_correction_factor(self):
        """
        Calculate the energy balance correction factor C.
        
        C = Σ(Hi + LEi) / Σ(Rn,i + Gi)
        """
        if len(self.daytime_data) == 0:
            print("No daytime data available for correction calculation!")
            return None
        
        # Calculate sums for correction factor
        sum_turbulent_fluxes = (self.daytime_data['H'] + self.daytime_data['LE']).sum()
        sum_available_energy = (self.daytime_data['Rn'] + self.G).sum()
        
        if sum_available_energy == 0:
            print("Warning: Sum of available energy is zero!")
            return None
        
        self.correction_factor = sum_turbulent_fluxes / sum_available_energy
        
        print(f"Sum of turbulent fluxes (H + LE): {sum_turbulent_fluxes:.2f} W m⁻²")
        print(f"Sum of available energy (Rn + G): {sum_available_energy:.2f} W m⁻²")
        print(f"Correction factor (C): {self.correction_factor:.4f}")
        
        return self.correction_factor
    
    def apply_correction(self):
        """
        Apply energy balance correction to H and LE fluxes.
        
        Hcorr = Hmeas / C
        LEcorr = LEmeas / C
        """
        if self.correction_factor is None:
            print("Correction factor not calculated. Run calculate_correction_factor() first.")
            return
        
        # Create corrected dataset
        self.corrected_data = self.data.copy()
        
        # Apply correction to all data (not just daytime)
        self.corrected_data['H_corrected'] = self.data['H'] / self.correction_factor
        self.corrected_data['LE_corrected'] = self.data['LE'] / self.correction_factor
        
        # Calculate corrected ET from corrected LE
        # ET = LE / λ (where λ is latent heat of vaporization)
        # Convert from W m⁻² to mm (for 10-minute intervals)
        time_interval_hours = 10 / 60  # 10 minutes in hours
        self.corrected_data['ET_corrected'] = (
            self.corrected_data['LE_corrected'] * time_interval_hours * 3600
        ) / (self.lambda_v * 1e6 * 1000)  # Convert to mm
        
        print("Energy balance correction applied successfully!")
    
    def calculate_daily_totals(self):
        """Calculate daily totals and statistics."""
        if self.corrected_data is None:
            print("No corrected data available. Run apply_correction() first.")
            return
        
        # Original daily ET
        original_daily_et = self.data['ET'].sum()
        
        # Corrected daily ET (ET24)
        corrected_daily_et = self.corrected_data['ET_corrected'].sum()
        
        # Daily sums for energy balance components
        daily_h_original = self.data['H'].sum()
        daily_le_original = self.data['LE'].sum()
        daily_h_corrected = self.corrected_data['H_corrected'].sum()
        daily_le_corrected = self.corrected_data['LE_corrected'].sum()
        daily_rn = self.data['Rn'].sum()
        
        # Energy balance closure
        original_closure = (daily_h_original + daily_le_original) / (daily_rn + self.G * len(self.data))
        corrected_closure = (daily_h_corrected + daily_le_corrected) / (daily_rn + self.G * len(self.data))
        
        self.daily_stats = {
            'original_daily_et_mm': original_daily_et,
            'corrected_daily_et_mm': corrected_daily_et,
            'ET24_mm': corrected_daily_et,  # Final ET24 value
            'daily_h_original': daily_h_original,
            'daily_le_original': daily_le_original,
            'daily_h_corrected': daily_h_corrected,
            'daily_le_corrected': daily_le_corrected,
            'daily_rn': daily_rn,
            'original_energy_closure': original_closure,
            'corrected_energy_closure': corrected_closure,
            'correction_factor': self.correction_factor,
            'improvement_factor': corrected_daily_et / original_daily_et if original_daily_et > 0 else np.nan
        }
        
        return self.daily_stats
    
    def print_results(self):
        """Print comprehensive results."""
        if not self.daily_stats:
            self.calculate_daily_totals()
        
        print("\n" + "="*60)
        print("ENERGY BALANCE RESIDUAL CORRECTION RESULTS")
        print("="*60)
        
        print(f"\n📊 DAILY EVAPOTRANSPIRATION:")
        print(f"   Original ET:     {self.daily_stats['original_daily_et_mm']:.3f} mm/day")
        print(f"   Corrected ET24:  {self.daily_stats['ET24_mm']:.3f} mm/day")
        print(f"   Improvement:     {self.daily_stats['improvement_factor']:.2f}x")
        
        print(f"\n⚡ ENERGY BALANCE COMPONENTS:")
        print(f"   H (original):    {self.daily_stats['daily_h_original']:.1f} W m⁻²·day⁻¹")
        print(f"   H (corrected):   {self.daily_stats['daily_h_corrected']:.1f} W m⁻²·day⁻¹")
        print(f"   LE (original):   {self.daily_stats['daily_le_original']:.1f} W m⁻²·day⁻¹")
        print(f"   LE (corrected):  {self.daily_stats['daily_le_corrected']:.1f} W m⁻²·day⁻¹")
        print(f"   Rn (net rad):    {self.daily_stats['daily_rn']:.1f} W m⁻²·day⁻¹")
        
        print(f"\n🔧 CORRECTION PARAMETERS:")
        print(f"   Correction factor (C): {self.daily_stats['correction_factor']:.4f}")
        print(f"   Energy closure (orig): {self.daily_stats['original_energy_closure']:.3f}")
        print(f"   Energy closure (corr): {self.daily_stats['corrected_energy_closure']:.3f}")
        
        print(f"\n🎯 FINAL RESULT:")
        print(f"   ET24 = {self.daily_stats['ET24_mm']:.3f} mm/day")
        print("="*60)
    
    def plot_results(self, figsize=(15, 10)):
        """Create comprehensive plots of the correction results."""
        if self.corrected_data is None:
            print("No corrected data available for plotting.")
            return
        
        fig, axes = plt.subplots(2, 3, figsize=figsize)
        fig.suptitle('Energy Balance Residual Correction Results', fontsize=16, fontweight='bold')
        
        # Plot 1: Time series of H and LE (original vs corrected)
        ax1 = axes[0, 0]
        daytime_mask = self.data['Rn'] > 20
        time_indices = np.arange(len(self.data[daytime_mask]))
        time_labels = self.data[daytime_mask]['time_label']
        
        ax1.plot(time_indices, self.data[daytime_mask]['H'], 'b-', alpha=0.7, label='H (original)')
        ax1.plot(time_indices, self.corrected_data[daytime_mask]['H_corrected'], 'r-', alpha=0.7, label='H (corrected)')
        ax1.set_ylabel('H (W m⁻²)')
        ax1.set_title('Sensible Heat Flux')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # Set x-axis labels for key times
        if len(time_indices) > 10:
            step = len(time_indices) // 5
            tick_positions = time_indices[::step]
            tick_labels = [time_labels.iloc[i] for i in range(0, len(time_labels), step)]
            ax1.set_xticks(tick_positions)
            ax1.set_xticklabels(tick_labels, rotation=45)
        
        # Plot 2: LE time series
        ax2 = axes[0, 1]
        ax2.plot(time_indices, self.data[daytime_mask]['LE'], 'g-', alpha=0.7, label='LE (original)')
        ax2.plot(time_indices, self.corrected_data[daytime_mask]['LE_corrected'], 'orange', alpha=0.7, label='LE (corrected)')
        ax2.set_ylabel('LE (W m⁻²)')
        ax2.set_title('Latent Heat Flux')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        if len(time_indices) > 10:
            ax2.set_xticks(tick_positions)
            ax2.set_xticklabels(tick_labels, rotation=45)
        
        # Plot 3: Energy balance closure
        ax3 = axes[0, 2]
        original_sum = self.data[daytime_mask]['H'] + self.data[daytime_mask]['LE']
        corrected_sum = (self.corrected_data[daytime_mask]['H_corrected'] + 
                        self.corrected_data[daytime_mask]['LE_corrected'])
        available_energy = self.data[daytime_mask]['Rn'] + self.G
        
        ax3.scatter(available_energy, original_sum, alpha=0.6, label='Original', s=20)
        ax3.scatter(available_energy, corrected_sum, alpha=0.6, label='Corrected', s=20)
        
        # Add 1:1 line
        max_val = max(available_energy.max(), original_sum.max(), corrected_sum.max())
        ax3.plot([0, max_val], [0, max_val], 'k--', alpha=0.8, label='1:1 line')
        
        ax3.set_xlabel('Available Energy (Rn + G)')
        ax3.set_ylabel('Turbulent Fluxes (H + LE)')
        ax3.set_title('Energy Balance Closure')
        ax3.legend()
        ax3.grid(True, alpha=0.3)
        
        # Plot 4: ET comparison
        ax4 = axes[1, 0]
        all_time_indices = np.arange(len(self.data))
        ax4.plot(all_time_indices, self.data['ET'], 'b-', alpha=0.7, label='Original ET')
        ax4.plot(all_time_indices, self.corrected_data['ET_corrected'], 
                'r-', alpha=0.7, label='Corrected ET')
        ax4.set_ylabel('ET (mm)')
        ax4.set_xlabel('Time')
        ax4.set_title('Evapotranspiration Comparison')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
        
        # Set x-axis for full day
        if len(all_time_indices) > 10:
            step = len(all_time_indices) // 8
            tick_pos = all_time_indices[::step]
            tick_lab = [self.data['time_label'].iloc[i] for i in range(0, len(self.data), step)]
            ax4.set_xticks(tick_pos)
            ax4.set_xticklabels(tick_lab, rotation=45)
        
        # Plot 5: Net radiation
        ax5 = axes[1, 1]
        ax5.plot(all_time_indices, self.data['Rn'], 'orange', alpha=0.8)
        ax5.axhline(y=20, color='r', linestyle='--', alpha=0.7, label='Threshold (20 W m⁻²)')
        ax5.set_ylabel('Rn (W m⁻²)')
        ax5.set_xlabel('Time')
        ax5.set_title('Net Radiation')
        ax5.legend()
        ax5.grid(True, alpha=0.3)
        
        if len(all_time_indices) > 10:
            ax5.set_xticks(tick_pos)
            ax5.set_xticklabels(tick_lab, rotation=45)
        
        # Plot 6: Daily summary bar chart
        ax6 = axes[1, 2]
        categories = ['Original ET', 'Corrected ET']
        values = [self.daily_stats['original_daily_et_mm'], self.daily_stats['ET24_mm']]
        colors = ['lightblue', 'lightcoral']
        
        bars = ax6.bar(categories, values, color=colors, alpha=0.8)
        ax6.set_ylabel('ET (mm/day)')
        ax6.set_title('Daily ET Comparison')
        ax6.grid(True, alpha=0.3, axis='y')
        
        # Add value labels on bars
        for bar, value in zip(bars, values):
            ax6.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                    f'{value:.3f}', ha='center', va='bottom', fontweight='bold')
        
        plt.tight_layout()
        plt.show()
    
    def export_corrected_data(self, output_file=None):
        """Export corrected data to Excel file."""
        if self.corrected_data is None:
            print("No corrected data to export.")
            return
        
        try:
            if output_file is None:
                # Create output filename in the same directory as input
                import os
                base_name = os.path.splitext(os.path.basename(self.file_path))[0]
                output_dir = os.path.dirname(self.file_path) if os.path.dirname(self.file_path) else '.'
                output_file = os.path.join(output_dir, f"{base_name}_corrected.xlsx")
            
            # Prepare export data - use time_label instead of datetime
            export_data = self.corrected_data[['time_label', 'ET', 'H', 'LE', 'Rn', 
                                             'H_corrected', 'LE_corrected', 'ET_corrected']].copy()
            
            # Add summary sheet
            with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
                export_data.to_excel(writer, sheet_name='Corrected_Data', index=False)
                
                # Create summary sheet
                summary_df = pd.DataFrame([self.daily_stats]).T
                summary_df.columns = ['Value']
                summary_df.to_excel(writer, sheet_name='Summary')
            
            print(f"Corrected data exported to: {output_file}")
            return output_file
            
        except Exception as e:
            print(f"Error exporting data: {e}")
            print("Attempting to export to current directory...")
            
            try:
                # Fallback: export to current directory
                fallback_file = f"licor_corrected_data.xlsx"
                export_data = self.corrected_data[['time_label', 'ET', 'H', 'LE', 'Rn', 
                                                 'H_corrected', 'LE_corrected', 'ET_corrected']].copy()
                
                with pd.ExcelWriter(fallback_file, engine='openpyxl') as writer:
                    export_data.to_excel(writer, sheet_name='Corrected_Data', index=False)
                    
                    summary_df = pd.DataFrame([self.daily_stats]).T
                    summary_df.columns = ['Value']
                    summary_df.to_excel(writer, sheet_name='Summary')
                
                print(f"Corrected data exported to current directory: {fallback_file}")
                return fallback_file
                
            except Exception as e2:
                print(f"Failed to export data: {e2}")
                print("Continuing without export...")
                return None

def run_ebr_correction(file_path, G=0, plot_results=True, export_data=True, rn_threshold=20):
    """
    Main function to run the complete EBR correction workflow.
    
    Parameters:
    file_path (str): Path to the input data file
    G (float): Soil heat flux (W m⁻²), default = 0
    plot_results (bool): Whether to create plots
    export_data (bool): Whether to export corrected data
    rn_threshold (float): Net radiation threshold for daytime filtering (W m⁻²)
    
    Returns:
    dict: Daily statistics including ET24 value
    """
    
    try:
        # Initialize correction object
        ebr = EnergyBalanceCorrection(file_path, G=G)
        
        # Run the correction workflow
        ebr.load_data()
        
        if not ebr.filter_daytime_data(rn_threshold=rn_threshold):
            print("Cannot proceed with correction due to insufficient daytime data.")
            return None
        
        ebr.calculate_correction_factor()
        ebr.apply_correction()
        daily_stats = ebr.calculate_daily_totals()
        
        # Print results
        ebr.print_results()
        
        # Optional plotting
        if plot_results:
            try:
                ebr.plot_results()
            except Exception as e:
                print(f"Error creating plots: {e}")
                print("Continuing without plots...")
        
        # Optional data export
        if export_data:
            try:
                ebr.export_corrected_data()
            except Exception as e:
                print(f"Export failed: {e}")
                print("Continuing without export...")
        
        return daily_stats
        
    except Exception as e:
        print(f"Error in EBR correction workflow: {e}")
        return None

# Example usage:
if __name__ == "__main__":
    # Replace with your file path
    file_path = r"D:\16FirstObjectiveFinal\EBR_correction.xlsx"  # or .csv
    
    print("Starting Energy Balance Residual Correction...")
    print("Note: Ignoring datetime column, treating as sequential 10-minute intervals")
    print("="*70)
    
    # Run the complete correction with error handling
    results = run_ebr_correction(
        file_path=file_path,
        G=0,  # Soil heat flux (W m⁻²) - set to 0 if not available
        plot_results=True,
        export_data=True,
        rn_threshold=20  # Net radiation threshold for daytime data
    )
    
    if results:
        print(f"\n🎯 FINAL ET24 VALUE: {results['ET24_mm']:.3f} mm/day")
        print(f"🔧 Correction Factor: {results['correction_factor']:.4f}")
        print(f"📈 Energy Closure Improvement: {results['original_energy_closure']:.3f} → {results['corrected_energy_closure']:.3f}")
    else:
        print("❌ Error: Could not complete EBR correction")

# Simple one-liner usage:
"""
# Just get the ET24 value quickly
results = run_ebr_correction("your_file.xlsx")
ET24 = results['ET24_mm']
print(f"ET24 = {ET24:.3f} mm/day")
"""

# Alternative step-by-step approach:
"""
# More control over the process
ebr = EnergyBalanceCorrection("your_data.xlsx", G=0)
ebr.load_data()

# Check your data structure
print("Data columns:", ebr.data.columns.tolist())
print("Sample data:")
print(ebr.data[['time_label', 'ET', 'H', 'LE', 'Rn']].head(10))

# Continue with analysis
ebr.filter_daytime_data(rn_threshold=20)
ebr.calculate_correction_factor()
ebr.apply_correction()
daily_stats = ebr.calculate_daily_totals()

# Get your results
ET24 = daily_stats['ET24_mm']
correction_factor = daily_stats['correction_factor']
print(f"Final Results:")
print(f"  ET24 = {ET24:.3f} mm/day")
print(f"  Correction Factor = {correction_factor:.4f}")
"""