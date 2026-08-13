import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd
import re

# ============================================================
# 1. FUNCIONES AUXILIARES PARA BINARIO DE 8 BITS CON SIGNO Y MAGNITUD
# ============================================================

def int_to_bin8(val: int) -> str:
    """Convierte un entero con signo (-127 a +127) a una cadena binaria de 8 bits (Signo y Magnitud).
    Bit 0 (MSB): 0 para +, 1 para -
    Bits 1-7: Magnitud de 7 bits
    """
    val_clamped = max(-127, min(127, val))
    sign_bit = '1' if val_clamped < 0 else '0'
    magnitude = format(abs(val_clamped) & 0x7F, '07b')
    return sign_bit + magnitude

def bin8_to_int(bin_str: str) -> int:
    """Convierte una cadena binaria de 8 bits (Signo y Magnitud) de vuelta a un entero con signo."""
    if not bin_str or len(bin_str) < 8:
        return 0
    sign = -1 if bin_str[0] == '1' else 1
    magnitude = int(bin_str[1:], 2)
    return sign * magnitude

# ============================================================
# 2. ANALIZADOR DE EXPRESIONES Y ENSAMBLADOR
# ============================================================

def parse_and_compile_expression(expr_str: str):
    """
    Analiza una cadena de expresión como '(50 - 10) / -2' o '10 + 20'
    y la compila en instrucciones y datos de Von Neumann.
    """
    clean_expr = expr_str.replace(" ", "")
    if not clean_expr:
        raise ValueError("La expresión no puede estar vacía.")

    tokens = []
    i = 0
    n = len(clean_expr)

    # Tokenizador robusto
    while i < n:
        char = clean_expr[i]
        
        if char in '()+*/':
            tokens.append(char)
            i += 1
        elif char == '-':
            # Determina si '-' es un signo negativo o un operador de resta 
            if i == 0 or clean_expr[i-1] in '(+*-/':
                i += 1
                num_str = '-'
                while i < n and clean_expr[i].isdigit():
                    num_str += clean_expr[i]
                    i += 1
                if len(num_str) == 1:
                    raise ValueError("Símbolo '-' inválido.")
                tokens.append(num_str)
            else:
                tokens.append('-') # Operador binario de resta
                i += 1
        elif char.isdigit():
            num_str = ""
            while i < n and clean_expr[i].isdigit():
                num_str += clean_expr[i]
                i += 1
            tokens.append(num_str)
        else:
            raise ValueError(f"Carácter no válido: '{char}'")

    # Extracción de números y operadores
    numbers = []
    operators = []

    for token in tokens:
        if token in ['+', '-', '*', '/']:
            operators.append(token)
        elif token not in ['(', ')']:
            try:
                num = int(token)
                if num < -127 or num > 127:
                    raise ValueError(f"El número {num} está fuera del rango 8-bit (-127 a 127).")
                numbers.append(num)
            except ValueError:
                raise ValueError(f"Número inválido: '{token}'")

    if not numbers:
        raise ValueError("No se encontraron números válidos.")

    if len(numbers) - 1 != len(operators):
        raise ValueError("Estructura de expresión matemática inválida.")

    return numbers, operators

# ============================================================
# 3. MOTOR DE CPU VON NEUMANN Y RASTREADOR DE HISTORIAL
# ============================================================

class VonNeumannCPU:
    OPCODES = {
        "+": "0001",    # Suma / Cargar
        "-": "0010",    # Resta
        "*": "0011",    # Multiplicación
        "/": "0100",    # División
        "STORE": "0101",# Guardar en Memoria
        "HALT": "0110"  # Detener ciclo CPU
    }

    def __init__(self):
        self.memory = ["00000000"] * 16
        self.pc = 0
        self.ac = 0
        self.history = []
        self.current_step = 0

    def load_preset(self, op_num: int):
        presets = {
            1: "8 + 16",
            2: "(3 - 1) * 7",
            3: "(13 - 5) / 2",
            4: "(7 * 8) - 26",
            5: "(5 - 3) / 2"
        }
        if op_num in presets:
            self.load_custom_expression(presets[op_num])

    def load_custom_expression(self, expr_str: str):
        numbers, operators = parse_and_compile_expression(expr_str)

        total_instructions = 1 + len(operators) + 1 + 1 # Primera carga + operaciones + Store + Halt
        total_data = len(numbers) + 1 # Operandos + espacio para el resultado
        
        if total_instructions + total_data > 16:
            raise ValueError(f"La operación requiere {total_instructions + total_data} casillas de memoria (máximo 16).")

        self.memory = ["00000000"] * 16
        self.pc = 0
        self.ac = 0
        self.history = []
        self.current_step = 0

        # Asignación de la disposición de memoria:
        data_start_addr = total_instructions
        result_addr = data_start_addr + len(numbers)

        # 1. Almacenar números en la memoria de datos
        for idx, num in enumerate(numbers):
            self.memory[data_start_addr + idx] = int_to_bin8(num)

        # 2. Almacenar instrucciones en la memoria
        inst_idx = 0

        # Primera instrucción: Sumar primer_numero (carga en el AC)
        addr_bin = format(data_start_addr, '04b')
        self.memory[inst_idx] = self.OPCODES["+"] + addr_bin
        inst_idx += 1

        # Instrucciones subsecuentes para los operadores
        for idx, op in enumerate(operators):
            op_code = self.OPCODES[op]
            target_addr_bin = format(data_start_addr + idx + 1, '04b')
            self.memory[inst_idx] = op_code + target_addr_bin
            inst_idx += 1

        # Mover a Memoria (Guardar Resultado)
        res_addr_bin = format(result_addr, '04b')
        self.memory[inst_idx] = self.OPCODES["STORE"] + res_addr_bin
        inst_idx += 1

        # Finalizar (Halt)
        self.memory[inst_idx] = self.OPCODES["HALT"] + "0000"

        # Generar traza paso a paso
        self._generate_execution_history()

    def _generate_execution_history(self):
        self.history = []
        running = True
        temp_pc = 0
        temp_ac = 0
        temp_mem = list(self.memory)

        # Captura del Estado Inicial
        self.history.append({
            "step": 0,
            "pc": temp_pc,
            "ac": temp_ac,
            "opcode": "N/A",
            "desc": "Estado Inicial (Programa cargado en memoria)",
            "memory": list(temp_mem)
        })

        step_counter = 1
        while running and temp_pc < len(temp_mem):
            inst = temp_mem[temp_pc]
            opcode = inst[:4]
            target_addr = int(inst[4:], 2)
            operand = bin8_to_int(temp_mem[target_addr])

            desc = ""
            if opcode == "0001":   # Suma
                temp_ac += operand
                desc = f"SUMAR {operand} de dir [{target_addr}] -> AC = {temp_ac}"
            elif opcode == "0010": # Resta
                temp_ac -= operand
                desc = f"RESTAR {operand} de dir [{target_addr}] -> AC = {temp_ac}"
            elif opcode == "0011": # Multiplicación
                temp_ac *= operand
                desc = f"MULTIPLICAR por {operand} de dir [{target_addr}] -> AC = {temp_ac}"
            elif opcode == "0100": # División
                if operand == 0:
                    desc = "ERROR: División por cero. Deteniendo."
                    running = False
                else:
                    temp_ac = int(temp_ac / operand)
                    desc = f"DIVIDIR por {operand} de dir [{target_addr}] -> AC = {temp_ac}"
            elif opcode == "0101": # Mover / Guardar
                temp_mem[target_addr] = int_to_bin8(temp_ac)
                desc = f"MOVER AC ({temp_ac}) a dir [{target_addr}] [Bin: {temp_mem[target_addr]}]"
            elif opcode == "0110": # Finalizar
                desc = "FINALIZAR programa."
                running = False
            else:
                desc = "Opcode desconocido. Deteniendo."
                running = False

            temp_pc += 1

            self.history.append({
                "step": step_counter,
                "pc": temp_pc,
                "ac": temp_ac,
                "opcode": opcode,
                "desc": desc,
                "memory": list(temp_mem)
            })
            step_counter += 1

    def get_memory_dataframe(self, memory_snapshot: list) -> pd.DataFrame:
        records = []
        for addr, val in enumerate(memory_snapshot):
            bin_addr = format(addr, '04b')
            sign_char = "+" if val[0] == '0' else "-"
            signed_dec = bin8_to_int(val)

            records.append({
                "Dirección (Bin)": bin_addr,
                "Dirección (Dec)": addr,
                "Contenido 8-Bit": val,
                "Signo (Bit 0)": f"{val[0]} ({sign_char})",
                "Valor Decimal": signed_dec
            })

        return pd.DataFrame(records)

# ============================================================
# 4. VENTANA EMERGENTE DE INTERFAZ GRÁFICA TKINTER
# ============================================================

class VonNeumannGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador Von Neumann 8-Bit (Ensamblador Personalizado)")
        self.root.geometry("880x780")
        self.root.resizable(True, True)

        self.cpu = VonNeumannCPU()

        self._build_ui()
        self.select_preset(1)

    def _build_ui(self):
        # Encabezado
        header_frame = ttk.Frame(self.root, padding=10)
        header_frame.pack(fill=tk.X)

        ttk.Label(
            header_frame, 
            text="Simulador Arquitectura Von Neumann", 
            font=("Helvetica", 16, "bold")
        ).pack(anchor=tk.W)

        ttk.Label(
            header_frame, 
            text="Soporte de números con signo (Bit 0), Historial de Pasos y Operaciones Personalizadas", 
            font=("Helvetica", 10, "italic")
        ).pack(anchor=tk.W)

        # Panel de Control
        controls_frame = ttk.LabelFrame(self.root, text=" Panel de Control y Operaciones ", padding=10)
        controls_frame.pack(fill=tk.X, padx=10, pady=5)

        # Fila 1: Lista desplegable de operaciones predefinidas
        ttk.Label(controls_frame, text="Operaciones Predefinidas:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)

        self.op_combobox = ttk.Combobox(controls_frame, state="readonly", width=30)
        self.op_combobox['values'] = (
            "1.  8 + 16 = 24",
            "2.  (3 - 1) * 7 = 14",
            "3.  (13 - 5) / 2 = 4",
            "4.  (7 * 8) - 26 = 30",
            "5.  (5 - 3) / 2 = 1"
        )
        self.op_combobox.current(0)
        self.op_combobox.grid(row=0, column=1, padx=5, pady=5)
        self.op_combobox.bind("<<ComboboxSelected>>", self._on_preset_change)

        # Fila 2: Entrada de expresión personalizada
        ttk.Label(controls_frame, text="Operación Personalizada:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        
        self.entry_custom = ttk.Entry(controls_frame, width=32)
        self.entry_custom.insert(0, "(50 - 10) / -2")
        self.entry_custom.grid(row=1, column=1, padx=5, pady=5)

        btn_compile = ttk.Button(controls_frame, text="⚡ Cargar Personalizada", command=self._on_custom_load)
        btn_compile.grid(row=1, column=2, padx=5, pady=5)

        # Fila 3: Botones de navegación
        btn_frame = ttk.Frame(controls_frame)
        btn_frame.grid(row=2, column=0, columnspan=3, pady=10)

        self.btn_prev = ttk.Button(btn_frame, text="⏮ Paso Anterior", command=self.prev_step)
        self.btn_prev.pack(side=tk.LEFT, padx=5)

        self.btn_next = ttk.Button(btn_frame, text="⏭ Siguiente Paso", command=self.next_step)
        self.btn_next.pack(side=tk.LEFT, padx=5)

        self.btn_reset = ttk.Button(btn_frame, text="🔄 Reiniciar", command=self.reset_op)
        self.btn_reset.pack(side=tk.LEFT, padx=5)

        # Marco de visualización de Registros de CPU
        reg_frame = ttk.LabelFrame(self.root, text=" Estado de Registros CPU ", padding=10)
        reg_frame.pack(fill=tk.X, padx=10, pady=5)

        self.lbl_pc = ttk.Label(reg_frame, text="PC: 0000", font=("Consolas", 11, "bold"))
        self.lbl_pc.grid(row=0, column=0, padx=15)

        self.lbl_ac = ttk.Label(reg_frame, text="AC: 0 (00000000)", font=("Consolas", 11, "bold"))
        self.lbl_ac.grid(row=0, column=1, padx=15)

        self.lbl_step = ttk.Label(reg_frame, text="Paso: 0/0", font=("Consolas", 11))
        self.lbl_step.grid(row=0, column=2, padx=15)

        self.lbl_action = ttk.Label(reg_frame, text="Acción: Ninguna", font=("Helvetica", 10, "italic"), foreground="blue")
        self.lbl_action.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=5, padx=15)

        # Panel de Tabla de Opcodes (Set de Instrucciones)
        opcodes_frame = ttk.LabelFrame(self.root, text=" Tabla de Opcodes (Set de Instrucciones CPU) ", padding=10)
        opcodes_frame.pack(fill=tk.X, padx=10, pady=5)

        opcodes_list = [
            ("0001", '"+"', "Suma / Cargar"),
            ("0010", '"-"', "Resta"),
            ("0011", '"*"', "Multiplicación"),
            ("0100", '"/"', "División"),
            ("0101", '"STORE"', "Guardar en Memoria"),
            ("0110", '"HALT"', "Finalizar Programa")
        ]

        for idx, (code, op_str, desc) in enumerate(opcodes_list):
            row = idx // 3
            col = idx % 3
            lbl_text = f"• {code}  ➔  {op_str:8s} ({desc})"
            lbl = ttk.Label(opcodes_frame, text=lbl_text, font=("Consolas", 9, "bold"))
            lbl.grid(row=row, column=col, sticky=tk.W, padx=15, pady=2)

        # Vista de Tabla de Memoria (Visualización con DataFrame de Pandas)
        table_frame = ttk.LabelFrame(self.root, text=" Tabla de Memoria Unificada (Pandas DataFrame) ", padding=10)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        columns = ("dir_bin", "dir_dec", "content_bin", "sign_bit", "dec_val")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=8)

        self.tree.heading("dir_bin", text="Dirección (Bin)")
        self.tree.heading("dir_dec", text="Dirección (Dec)")
        self.tree.heading("content_bin", text="Contenido 8-Bit")
        self.tree.heading("sign_bit", text="Signo (Bit 0)")
        self.tree.heading("dec_val", text="Valor Decimal")

        self.tree.column("dir_bin", anchor=tk.CENTER, width=120)
        self.tree.column("dir_dec", anchor=tk.CENTER, width=110)
        self.tree.column("content_bin", anchor=tk.CENTER, width=140)
        self.tree.column("sign_bit", anchor=tk.CENTER, width=120)
        self.tree.column("dec_val", anchor=tk.CENTER, width=120)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def select_preset(self, op_num: int):
        try:
            self.cpu.load_preset(op_num)
            self.update_gui_state()
        except ValueError as e:
            messagebox.showerror("Error de Compilación", str(e))

    def _on_preset_change(self, event):
        op_idx = self.op_combobox.current() + 1
        self.select_preset(op_idx)

    def _on_custom_load(self):
        expr = self.entry_custom.get()
        try:
            self.cpu.load_custom_expression(expr)
            self.update_gui_state()
            messagebox.showinfo("Éxito", f"Operación '{expr}' compilada y cargada en memoria correctamente.")
        except ValueError as e:
            messagebox.showerror("Error de Compilación", str(e))

    def next_step(self):
        if self.cpu.current_step < len(self.cpu.history) - 1:
            self.cpu.current_step += 1
            self.update_gui_state()
        else:
            messagebox.showinfo("Ejecución Finalizada", "Ha llegado al final de la ejecución de esta operación.")

    def prev_step(self):
        if self.cpu.current_step > 0:
            self.cpu.current_step -= 1
            self.update_gui_state()

    def reset_op(self):
        self.cpu.current_step = 0
        self.update_gui_state()

    def update_gui_state(self):
        current_state = self.cpu.history[self.cpu.current_step]

        bin_pc = format(current_state["pc"], '04b')
        bin_ac = int_to_bin8(current_state["ac"])

        self.lbl_pc.config(text=f"PC: {bin_pc}")
        self.lbl_ac.config(text=f"AC: {current_state['ac']} ({bin_ac})")
        self.lbl_step.config(text=f"Paso: {self.cpu.current_step}/{len(self.cpu.history)-1}")
        self.lbl_action.config(text=f"Acción: {current_state['desc']}")

        self.btn_prev.config(state=tk.NORMAL if self.cpu.current_step > 0 else tk.DISABLED)
        self.btn_next.config(state=tk.NORMAL if self.cpu.current_step < len(self.cpu.history)-1 else tk.DISABLED)

        # Construir DataFrame de Pandas para el estado de la memoria
        df = self.cpu.get_memory_dataframe(current_state["memory"])

        for item in self.tree.get_children():
            self.tree.delete(item)

        for _, row in df.iterrows():
            self.tree.insert("", tk.END, values=(
                row["Dirección (Bin)"],
                row["Dirección (Dec)"],
                row["Contenido 8-Bit"],
                row["Signo (Bit 0)"],
                row["Valor Decimal"]
            ))


if __name__ == "__main__":
    root = tk.Tk()
    app = VonNeumannGUI(root)
    root.mainloop()